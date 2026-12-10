// @vitest-environment jsdom
import { afterEach, expect, test, vi } from 'vitest';
import { IDLE_MS, RESUMED, isIdle, resetActivityTracking, startActivityTracking } from '../frontend-web/src/utils/userActivity';

afterEach(() => { vi.restoreAllMocks(); resetActivityTracking(); });

test('nothing is idle until tracking starts, so tests and embedded views keep refreshing', () => {
  vi.spyOn(Date, 'now').mockReturnValue(Date.now() + IDLE_MS * 10);
  expect(isIdle()).toBe(false);
});

test('background refreshes pause after five quiet minutes and resume at the first activity', () => {
  const start = Date.now(); const clock = vi.spyOn(Date, 'now').mockReturnValue(start);
  startActivityTracking();
  clock.mockReturnValue(start + IDLE_MS - 1000); expect(isIdle()).toBe(false);
  clock.mockReturnValue(start + IDLE_MS + 1000); expect(isIdle()).toBe(true);
  const resumed = vi.fn(); window.addEventListener(RESUMED, resumed);
  window.dispatchEvent(new Event('keydown'));
  expect(resumed).toHaveBeenCalledTimes(1); expect(isIdle()).toBe(false);
  window.dispatchEvent(new Event('keydown')); expect(resumed).toHaveBeenCalledTimes(1); // only once per idle stretch
  window.removeEventListener(RESUMED, resumed);
});
