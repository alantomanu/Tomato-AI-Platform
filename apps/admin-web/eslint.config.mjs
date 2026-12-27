import nextCoreWebVitals from "eslint-config-next/core-web-vitals";

const nextConfigs = Array.isArray(nextCoreWebVitals)
  ? nextCoreWebVitals
  : nextCoreWebVitals.default;

/** @type {import("eslint").Linter.Config[]} */
const eslintConfig = [
  {
    ignores: ["node_modules/**", ".next/**", "out/**"],
  },
  ...nextConfigs,
  {
    rules: {
      // React Compiler / hooks plugin flags common data-fetch + dialog-reset patterns; revisit incrementally.
      "react-hooks/set-state-in-effect": "off",
      "react-hooks/refs": "off",
      "no-restricted-syntax": [
        "error",
        {
          selector:
            "MemberExpression[object.type='MemberExpression'][object.object.name='process'][object.property.name='env'][property.type='Identifier'][property.name=/^NEXT_PUBLIC_/]",
          message:
            "Do not use process.env.NEXT_PUBLIC_* — use runtime GET /bootstrap (build once, run anywhere).",
        },
      ],
    },
  },
];

export default eslintConfig;
