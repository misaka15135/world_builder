// Bundle self-contained snapshots for offline inspection. No network access.
const fs = require("node:fs");
const path = require("node:path");
const esbuild = require("esbuild");
const root = path.resolve(process.argv[2] || "showcases");
const general = fs.existsSync(path.join(root, "inside/inside.glb"));
const scenes = (general ? ["inside", "outside"] : ["Aster", "Porto"]).map(
  (name) => {
    const dir = path.join(root, name);
    const report = JSON.parse(
      fs.readFileSync(path.join(dir, "report.json"), "utf8"),
    );
    const glb = fs.readFileSync(path.join(dir, name + ".glb"));
    if (
      require("node:crypto").createHash("sha256").update(glb).digest("hex") !==
      report.sha256
    )
      throw Error("GLB 与导出记录不一致");
    return {
      title: report.title,
      version: report.version,
      size: report.sizeM,
      triangles: report.triangles,
      data: glb.toString("base64"),
    };
  },
);
const js = esbuild.buildSync({
  entryPoints: [path.join(__dirname, "viewer.js")],
  bundle: true,
  minify: true,
  legalComments: "inline",
  write: false,
}).outputFiles[0].text;
const license = fs.readFileSync(
  require.resolve("three").replace(/build[\\/]three.cjs$/, "LICENSE"),
  "utf8",
);
const page = fs
  .readFileSync(path.join(__dirname, "viewer.html"), "utf8")
  .replace("<!--three-->", () => "<!--\n" + license + "\n-->")
  .replace(
    "/*application*/",
    () =>
      "const models=" +
      JSON.stringify(scenes).replaceAll("<", "\\u003c") +
      ";\n" +
      js.replaceAll("</script", "<\\/script"),
  );
fs.writeFileSync(path.join(root, "Explore.html"), page);
