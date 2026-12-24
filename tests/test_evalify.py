"""Host-judged evaluation records and bounded offline framework analysis."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parent.parent
HELPER = ROOT / 'skills/learn/skills/evalify/scripts/evalify.py'
PROMPTFOO = os.environ.get('TKSTACK_PROMPTFOO_BIN')
PROMPTFOO_ENGINES = json.loads((ROOT / 'skills/learn/skills/evalify/requirements/package-lock.json').read_text())['packages']['node_modules/promptfoo']['engines']


class EvalifyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='evalify-test-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        package = self.root / '.tkstack/runtime/evalify/node_modules/promptfoo'
        package.mkdir(parents=True)
        self.pkg = package / 'package.json'
        self.pkg.write_text(json.dumps({'version': '0.128.0', 'engines': PROMPTFOO_ENGINES}))
        (package / 'index.js').write_text('''
const fs = require('fs'), cp = require('child_process');
module.exports = {assertions: {runAssertion: async ({assertion, providerResponse}) => {
  fs.appendFileSync('calls', 'call\\n');
  if (fs.existsSync('hang')) {
    const child = cp.spawn(process.execPath, ['-e', 'setTimeout(()=>{}, 30000)'], {stdio: 'ignore'});
    fs.writeFileSync('child.pid', String(child.pid));
    fs.writeFileSync('parent.tmp', String(process.pid));
    fs.renameSync('parent.tmp', 'parent.pid');
    await new Promise(() => {});
  }
  if (fs.existsSync('slow')) await new Promise(resolve => setTimeout(resolve, 700));
  return {pass: assertion.value === providerResponse.output};
}}};
''')
        self.data = {'version': 1, 'source': 'invoking-agent', 'cases': [
            {'id': 'good', 'judgment': True, 'reference': True, 'elapsed_ms': 10},
            {'id': 'bad', 'judgment': False, 'reference': False, 'elapsed_ms': None},
            {'id': 'current', 'judgment': True, 'reference': None, 'elapsed_ms': 4}]}
        self.save()

    def save(self):
        (self.root / 'cases.json').write_text(json.dumps(self.data))

    def cli(self, operation, receipt, extra=()):
        return subprocess.run([sys.executable, str(HELPER), operation, '--project', str(self.root),
            '--cases', 'cases.json', '--receipt', receipt, *extra], capture_output=True, text=True, timeout=30)

    def test_validated_host_judgments_are_scored_without_model_selection(self):
        valid = self.cli('validate', 'validate.time.json')
        self.assertEqual(valid.returncode, 0, valid.stderr)
        self.assertFalse((self.root / 'calls').exists())
        result = self.cli('run', 'run.time.json', ['--output', 'result.json'])
        self.assertEqual(result.returncode, 0, result.stderr)
        receipt = json.loads((self.root / 'run.time.json').read_text())
        scores = json.loads((self.root / 'result.json').read_text())
        self.assertEqual(scores['calibration']['matched'], 2)
        self.assertEqual(scores['calibration']['total'], 2)
        self.assertEqual(scores['current'], {'passed': 1, 'total': 1})
        self.assertEqual((receipt['source'], receipt['framework'], receipt['status']),
                         ('invoking-agent', 'promptfoo assertions', 'pass'))
        self.assertGreaterEqual(receipt['elapsed_ms'], 0)
        routed = subprocess.run([sys.executable, '-B', str(ROOT / 'src/tkstack.py'), '--project', str(self.root),
            'skills', 'learn', '--', 'evalify', 'native', 'run', '--project', str(self.root),
            '--cases', 'cases.json', '--receipt', 'typed.time.json', '--output', 'typed.json'],
            cwd=self.root, capture_output=True, text=True, timeout=45)
        self.assertEqual(routed.returncode, 0, routed.stderr)
        self.assertEqual(json.loads(routed.stdout)['status'], 'pass')
        self.data['cases'][0]['judgment'] = False
        self.save()
        self.assertEqual(self.cli('run', 'mismatch.time.json', ['--output', 'mismatch.json']).returncode, 0)
        self.assertEqual(json.loads((self.root / 'mismatch.json').read_text())['calibration']['matched'], 1)

    def test_calibration_distinguishes_false_positives_from_false_negatives(self):
        self.data['cases'] = [
            {'id': 'true-positive', 'judgment': True, 'reference': True, 'elapsed_ms': 1},
            {'id': 'true-negative', 'judgment': False, 'reference': False, 'elapsed_ms': 1},
            {'id': 'false-positive', 'judgment': True, 'reference': False, 'elapsed_ms': 1},
            {'id': 'false-negative', 'judgment': False, 'reference': True, 'elapsed_ms': 1}]
        self.save()
        result = self.cli('run', 'confusion.time.json', ['--output', 'confusion.json'])
        self.assertEqual(result.returncode, 0, result.stderr)
        calibration = json.loads((self.root / 'confusion.json').read_text())['calibration']
        self.assertEqual(calibration['confusion'], {'true_positive': 1, 'true_negative': 1,
                                                    'false_positive': 1, 'false_negative': 1})

    def test_host_timing_summary_preserves_unknown_observations(self):
        self.data['cases'][0]['elapsed_ms'] = 10
        self.data['cases'][1]['elapsed_ms'] = None
        self.data['cases'][2]['elapsed_ms'] = 4
        self.save()
        result = self.cli('run', 'timing.time.json', ['--output', 'timing.json'])
        self.assertEqual(result.returncode, 0, result.stderr)
        summary = json.loads((self.root / 'timing.json').read_text())['timing']
        self.assertEqual(summary, {'observed': 2, 'missing': 1, 'median_ms': 7, 'max_ms': 10})
        self.data['cases'][0]['elapsed_ms'] = 0
        self.save()
        result = self.cli('run', 'zero.time.json', ['--output', 'zero.json'])
        self.assertEqual(result.returncode, 0, result.stderr)
        summary = json.loads((self.root / 'zero.json').read_text())['timing']
        self.assertEqual(summary, {'observed': 2, 'missing': 1, 'median_ms': 2, 'max_ms': 4})
        for case in self.data['cases']:
            case['elapsed_ms'] = None
        self.save()
        result = self.cli('run', 'unknown.time.json', ['--output', 'unknown.json'])
        self.assertEqual(result.returncode, 0, result.stderr)
        summary = json.loads((self.root / 'unknown.json').read_text())['timing']
        self.assertEqual(summary, {'observed': 0, 'missing': 3, 'median_ms': None, 'max_ms': None})

    def test_alternate_model_executable_and_malformed_records_are_rejected_before_dispatch(self):
        for flag in ('--model', '--provider', '--executable', '--config'):
            with self.subTest(flag=flag):
                result = self.cli('run', 'blocked.json', ['--output', 'blocked-result.json', flag, 'other'])
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse((self.root / 'calls').exists())
        for bad in ('wrong-source', 'duplicate', 'invalid-time', 'boolean-time', 'extra-field', 'oversized'):
            with self.subTest(bad=bad):
                data = json.loads(json.dumps(self.data))
                if bad == 'wrong-source': data['source'] = 'external'
                if bad == 'duplicate': data['cases'].append(data['cases'][0])
                if bad == 'invalid-time': data['cases'][0]['elapsed_ms'] = -1
                if bad == 'boolean-time': data['cases'][0]['elapsed_ms'] = True
                if bad == 'extra-field': data['cases'][0]['provider'] = 'unexpected'
                (self.root / 'cases.json').write_text(' ' * (1024 * 1024 + 1) if bad == 'oversized' else json.dumps(data))
                receipt = f'bad-{bad}.time.json'
                result = self.cli('validate', receipt)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse((self.root / receipt).exists())
        self.save()
        fake = self.root / 'bin'
        fake.mkdir()
        node = fake / 'node'
        node.write_text("#!/bin/sh\nprintf '%s\\n' 22.22.1\n")
        node.chmod(0o755)
        env = os.environ.copy()
        env['PATH'] = str(fake) + os.pathsep + env.get('PATH', '')
        rejected = subprocess.run([sys.executable, str(HELPER), 'run', '--project', str(self.root),
            '--cases', 'cases.json', '--receipt', 'old-node.json', '--output', 'old-node-result.json'],
            env=env, capture_output=True, text=True, timeout=30)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn('UnsupportedNode', rejected.stderr)
        self.assertIn('22.22.1', rejected.stderr)
        self.assertFalse((self.root / 'old-node.json').exists())
        self.assertFalse((self.root / 'calls').exists())
        self.assertFalse(subprocess.run([sys.executable,'-c',"import sys;sys.path[:0]=[sys.argv[1]];from evalify import node_satisfies as c;assert c((22,0,0),'>=22 <26') and not c((26,0,0),'>=22 <26') and c((22,5,1),'>=22.0.0 <23') and not c((23,0,0),'>=22.0.0 <23')",str(HELPER.parent)],timeout=30).returncode)
        data = json.loads(self.pkg.read_text())
        data['engines'] = {'node': '>=1'}
        self.pkg.write_text(json.dumps(data))
        bad = self.cli('run', 'r.json', ['--output', 'x.json'])
        self.assertNotEqual(bad.returncode,0)
        self.assertIn('packaged Promptfoo', bad.stderr)

    def test_extreme_host_duration_fails_cleanly_before_dispatch(self):
        self.data['cases'][0]['elapsed_ms'] = 10 ** 1000
        self.save()
        result = self.cli('run', 'extreme.time.json', ['--output', 'extreme.json'])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Elapsed milliseconds', result.stderr)
        self.assertNotIn('Traceback', result.stderr)
        self.assertFalse((self.root / 'calls').exists())

    @unittest.skipUnless(os.name == 'posix' and hasattr(os, 'waitid') and hasattr(os, 'WNOWAIT'), 'POSIX process supervision')
    def test_direct_analysis_keeps_ownership_until_group_cleanup(self):
        wrapper = '''import os, sys
sys.path.insert(0, sys.argv.pop(1))
import evalify
original = os.killpg
def guarded(pid, sig):
    try:
        os.waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
    except ChildProcessError:
        raise RuntimeError('group leader was already reaped')
    return original(pid, sig)
os.killpg = guarded
raise SystemExit(evalify.main())
'''
        env = {key: value for key, value in os.environ.items() if key != 'TKSTACK_CODIFY_EXECUTION'}
        result = subprocess.run([sys.executable, '-c', wrapper, str(HELPER.parent), 'run',
            '--project', str(self.root), '--cases', 'cases.json', '--receipt', 'owned.json',
            '--output', 'owned-result.json'], env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads((self.root / 'owned.json').read_text())['status'], 'pass')

    @unittest.skipUnless(os.name == 'posix' and Path('/proc').is_dir(), 'POSIX process cleanup fixture')
    def test_timeout_stops_offline_analysis_group_and_records_elapsed_time(self):
        (self.root / 'hang').touch()
        result = self.cli('run', 'timeout.json', ['--output', 'timeout-result.json', '--timeout', '1'])
        self.assertEqual(result.returncode, 124, result.stderr)
        receipt = json.loads((self.root / 'timeout.json').read_text())
        self.assertEqual((receipt['status'], receipt['timeout_seconds']), ('timeout', 1))
        self.assertGreaterEqual(receipt['elapsed_ms'], 500)
        child = int((self.root / 'child.pid').read_text())
        try:
            state = Path(f'/proc/{child}/stat')
            alive = state.exists() and state.read_text().split(') ', 1)[1].split()[0] != 'Z'
            self.assertFalse(alive, 'Timed-out analysis left its child process running')
        finally:
            try:
                os.kill(child, signal.SIGKILL)
            except ProcessLookupError:
                pass

    @unittest.skipUnless(os.name == 'posix' and Path('/proc').is_dir(), 'POSIX process cleanup fixture')
    def test_interrupted_analysis_records_outcome_and_stops_its_group(self):
        (self.root / 'hang').touch()
        env = {key: value for key, value in os.environ.items() if key != 'TKSTACK_CODIFY_EXECUTION'}
        process = subprocess.Popen([sys.executable, str(HELPER), 'run', '--project', str(self.root),
            '--cases', 'cases.json', '--receipt', 'interrupted.json', '--output', 'interrupted-result.json'],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        pids = []
        try:
            deadline = time.monotonic() + 8
            while not (self.root / 'parent.pid').exists() and time.monotonic() < deadline:
                time.sleep(.02)
            pids = [int((self.root / name).read_text()) for name in ('parent.pid', 'child.pid')]
            process.terminate()
            out, err = process.communicate(timeout=10)
            self.assertEqual(process.returncode, 143, out + err)
            receipt = json.loads((self.root / 'interrupted.json').read_text())
            self.assertEqual(receipt['status'], 'interrupted')
            for pid in pids:
                stat = Path(f'/proc/{pid}/stat')
                alive = stat.exists() and stat.read_text().split(') ', 1)[1].split()[0] != 'Z'
                self.assertFalse(alive, f'Interrupted analysis left process {pid} running')
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=5)
            for pid in pids:
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass

    def test_concurrent_analysis_reserves_receipt_and_output_before_dispatch(self):
        (self.root / 'slow').touch()
        self.data['cases'] = self.data['cases'][:1]
        self.save()
        for collision in ('receipt', 'output'):
            with self.subTest(collision=collision):
                calls = self.root / 'calls'
                calls.unlink(missing_ok=True)
                commands = []
                for index in range(2):
                    receipt = 'same-receipt.json' if collision == 'receipt' else f'receipt-{index}.json'
                    output = 'same-output.json' if collision == 'output' else f'output-{index}.json'
                    commands.append([sys.executable, str(HELPER), 'run', '--project', str(self.root),
                        '--cases', 'cases.json', '--receipt', receipt, '--output', output])
                processes = [subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for command in commands]
                results = [process.communicate(timeout=10) for process in processes]
                self.assertEqual(sorted(process.returncode for process in processes), [0, 1], results)
                self.assertEqual(calls.read_text().splitlines(), ['call'])
                for path in self.root.glob('*.json'):
                    if path.name != 'cases.json': path.unlink()

    @unittest.skipUnless(PROMPTFOO, 'set TKSTACK_PROMPTFOO_BIN for real Promptfoo assertions')
    def test_real_promptfoo_scores_preexisting_host_judgments_without_a_model(self):
        modules = next(path for path in Path(PROMPTFOO).resolve().parents if path.name == 'node_modules')
        local_modules = self.root / '.tkstack/runtime/evalify/node_modules'
        import shutil
        shutil.rmtree(local_modules)
        local_modules.symlink_to(modules, target_is_directory=True)
        result = self.cli('run', 'native.time.json', ['--output', 'native.json'])
        self.assertEqual(result.returncode, 0, result.stderr)
        scores = json.loads((self.root / 'native.json').read_text())
        self.assertEqual(scores['calibration']['matched'], 2)
        self.assertEqual(scores['calibration']['total'], 2)
        self.assertEqual(scores['current'], {'passed': 1, 'total': 1})


if __name__ == '__main__':
    unittest.main()
