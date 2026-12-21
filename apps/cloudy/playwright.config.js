import {defineConfig,devices} from '@playwright/test';

export default defineConfig({
  testDir:'./e2e',
  use:{
    baseURL:'http://127.0.0.1:4173',
    launchOptions:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE?{
      executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE,
    }:undefined,
  },
  webServer:{
    command:'npm run preview -- --host 127.0.0.1 --port 4173 --strictPort',
    url:'http://127.0.0.1:4173',
  },
  projects:[
    {name:'desktop',use:{...devices['Desktop Chrome']}},
    {name:'mobile viewport',use:{...devices['Pixel 7']}},
  ],
});
