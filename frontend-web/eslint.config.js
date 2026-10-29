import js from '@eslint/js'
import globals from 'globals'
import reactHooks from 'eslint-plugin-react-hooks'
import reactRefresh from 'eslint-plugin-react-refresh'
import { defineConfig, globalIgnores } from 'eslint/config'

// JSX identifiers are references even though they are not Identifier AST nodes.
const jsxReferences = {
  rules: {
    references: { create(context) { return {
      JSXOpeningElement(node) {
        let name = node.name
        while (name.type === 'JSXMemberExpression') name = name.object
        if (name.type === 'JSXIdentifier' && /^[A-Z]/.test(name.name)) context.sourceCode.markVariableAsUsed(name.name, node)
      },
    } } },
  },
}

export default defineConfig([
  globalIgnores(['dist', 'coverage', 'node_modules', '.cache']),
  {
    files: ['**/*.{js,jsx}'],
    extends: [
      js.configs.recommended,
      reactHooks.configs.flat.recommended,
      reactRefresh.configs.vite,
    ],
    languageOptions: {
      globals: globals.browser,
      parserOptions: { ecmaFeatures: { jsx: true } },
    },
    plugins: { 'jsx-references': jsxReferences },
    rules: {
      'jsx-references/references': 'error',
      // The project does not enable React Compiler. Synchronous effect setup
      // remains an advisory performance check; hook order and purity stay errors.
      'react-hooks/set-state-in-effect': 'warn',
      'react-refresh/only-export-components': ['error', { allowConstantExport: true, allowExportNames: ['useAuth', 'useToast'] }],
    },
  },
  { files: ['cypress/**/*.js'], languageOptions: { globals: { ...globals.browser, ...globals.mocha, cy: 'readonly', Cypress: 'readonly' } } },
  { files: ['*.config.js', 'debug.js'], languageOptions: { globals: globals.node } },
])
