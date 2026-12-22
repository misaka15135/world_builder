const fs = require("node:fs");
const validator = require("gltf-validator");

(async () => {
  for (const file of process.argv.slice(2)) {
    const report = await validator.validateBytes(
      new Uint8Array(fs.readFileSync(file)),
    );
    const { numErrors, numWarnings, numInfos, messages } = report.issues;
    console.log(
      file,
      report.validatorVersion,
      { numErrors, numWarnings, numInfos },
      messages.slice(0, 2),
    );
    if (numErrors) process.exitCode = 1;
  }
})();
