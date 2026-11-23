// Jest set-up using Next.js's built-in SWC transform (https://nextjs.org/docs/app/guides/testing/jest)
const nextJest = require("next/jest");

const createJestConfig = nextJest({ dir: "./" });

module.exports = createJestConfig({
  testEnvironment: "jsdom",
  setupFilesAfterEnv: ["<rootDir>/jest.setup.js"],
  moduleNameMapper: { "^@/(.*)$": "<rootDir>/$1" },
  testPathIgnorePatterns: ["/node_modules/", "/.next/"],
  collectCoverageFrom: ["src/lib/**/*.{js,ts}", "components/**/*.tsx", "app/login/page.tsx"],
});
