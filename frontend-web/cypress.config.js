import { defineConfig } from 'cypress';

export default defineConfig({
  experimentalMemoryManagement: true,
  numTestsKeptInMemory: 0,
  e2e: {
    supportFile: false,
    baseUrl: "http://localhost:5173",
    viewportWidth: 1280,
    viewportHeight: 720,
    video: false,
    screenshotOnRunFailure: true,
    defaultCommandTimeout: 8000,
  },
});
