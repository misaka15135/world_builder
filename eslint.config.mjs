import globals from "globals";

export default [
  { ignores: ["ui/app.bundle.js"] },
  {
    files: ["ui/**/*.js"],
    languageOptions: { globals: globals.browser },
    rules: {
      "no-undef": "error",
      "no-unused-vars": ["error", { caughtErrors: "none" }],
      "no-duplicate-imports": "error",
      "no-unreachable": "error",
      "no-const-assign": "error",
      "no-redeclare": "error",
      "no-dupe-keys": "error",
    },
  },
];
