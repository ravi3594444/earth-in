import js from '@eslint/js';
import globals from 'globals';
import react from 'eslint-plugin-react';
import hooks from 'eslint-plugin-react-hooks';

const guidance='Use the accessible, cancellable in-app dialog instead of blocking the page.';
export default [
  {ignores:['dist/**','node_modules/**','test-results/**','playwright-report/**']},
  js.configs.recommended,
  {files:['**/*.{js,jsx}'],languageOptions:{globals:globals.node}},
  {
    files:['src/**/*.{js,jsx}'],
    languageOptions:{globals:globals.browser,parserOptions:{ecmaFeatures:{jsx:true}}},
    plugins:{react,'react-hooks':hooks},
    rules:{
      'react/jsx-uses-react':'error',
      'react/jsx-uses-vars':'error',
      'react-hooks/rules-of-hooks':'error',
      'no-restricted-globals':['error',{name:'prompt',message:guidance}],
      'no-restricted-properties':['error',...['window','globalThis','self'].map(object=>({object,property:'prompt',message:guidance}))],
    },
  },
];
