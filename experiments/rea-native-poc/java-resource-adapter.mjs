// SPDX-License-Identifier: MIT
// Self-authored resource adapter. Leaves REA code and analysis data unchanged.
// This is an adapted launch, not a stock REA CLI benchmark.
import cp from 'node:child_process';
import {syncBuiltinESMExports} from 'node:module';
const JAVA = `${process.env.JAVA_HOME}/bin/java`;
const FLAGS = ['-Xmx384m', '-XX:ReservedCodeCacheSize=32m',
 '-XX:CompressedClassSpaceSize=64m', '-XX:ActiveProcessorCount=1',
 '-XX:-UsePerfData', `-XX:ErrorFile=${process.env.REA_TEST_ROOT}/hs_err_pid%p.log`];
for (const name of ['spawn', 'spawnSync', 'execFile', 'execFileSync']) {
 const original = cp[name];
 cp[name] = function(command, args, ...rest) {
  if (command === JAVA && Array.isArray(args)) args = [...FLAGS, ...args];
  return original.call(this, command, args, ...rest);
 };
}
syncBuiltinESMExports();
