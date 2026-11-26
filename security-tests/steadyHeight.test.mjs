import { afterEach, beforeEach, expect, test } from 'vitest';
import React, { act, useState } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import useSteadyHeight from '../frontend-web/src/hooks/useSteadyHeight';

const saved = {};
let host, root, observers, size, rowHeight;
beforeEach(() => {
  for (const key of ['ResizeObserver', 'requestAnimationFrame', 'cancelAnimationFrame']) saved[key] = globalThis[key];
  saved.rect = Element.prototype.getBoundingClientRect;
  globalThis.IS_REACT_ACT_ENVIRONMENT = true; observers = []; size = { width: 400, height: 300 }; rowHeight = 50;
  globalThis.ResizeObserver = class { constructor(callback) { this.callback = callback; this.nodes = []; observers.push(this); } observe(node) { this.nodes.push(node); } disconnect() { this.nodes = []; } };
  globalThis.requestAnimationFrame = callback => { callback(); return 1; }; globalThis.cancelAnimationFrame = () => {};
  Element.prototype.getBoundingClientRect = function () { return this.dataset?.row !== undefined ? { width: size.width, height: rowHeight } : { width: size.width, height: size.height }; };
  host = document.createElement('div'); document.body.append(host); root = createRoot(host);
});
afterEach(async () => {
  await act(async () => root.unmount()); host.remove();
  for (const key of ['ResizeObserver', 'requestAnimationFrame', 'cancelAnimationFrame']) globalThis[key] = saved[key];
  Element.prototype.getBoundingClientRect = saved.rect;
});
const fire = () => act(async () => { for (const observer of observers) if (observer.nodes.length) observer.callback([]); });
let control;
function List() {
  const [shown, show] = useState(false), [loading, load] = useState(true), [clear, setClear] = useState(false), [rows, setRows] = useState(0), [empty, setEmpty] = useState(false);
  control = { show, load, setClear, setRows, setEmpty };
  const [ref, style] = useSteadyHeight({ paused: loading, clear, rows, rowHeight: 40 });
  return shown ? React.createElement('section', { ref, style, id: 'list' }, empty ? React.createElement('p', null, 'Nothing here') : React.createElement('div', { 'data-row': '' })) : React.createElement('p', null, 'Loading');
}
const minHeight = () => document.getElementById('list').style.minHeight;

test('a list that appears later keeps its tallest height; loading is ignored; a real new width resets it', async () => {
  await act(async () => root.render(React.createElement(List)));
  await act(async () => control.show(true));
  size.height = 900; await fire(); expect(minHeight()).toBe('');
  size.height = 500; await act(async () => control.load(false)); await fire(); expect(minHeight()).toBe('500px');
  size.height = 200; await fire(); expect(minHeight()).toBe('500px');
  size.width = 385; await fire(); expect(minHeight()).toBe('500px'); // a scrollbar's worth of width keeps it
  size.width = 300; size.height = 250; await fire(); expect(minHeight()).toBe('250px');
  await act(async () => control.show(false)); await act(async () => control.show(true));
  expect(observers.filter(observer => observer.nodes.length)).toHaveLength(1);
});

test('the height is taken when loading ends even if no resize is reported, rows are reserved, and clear empties it', async () => {
  await act(async () => root.render(React.createElement(List)));
  await act(async () => control.show(true));
  size.height = 320;
  await act(async () => control.load(false)); // no observer callback after this
  expect(minHeight()).toBe('320px');
  await act(async () => control.setRows(10)); expect(minHeight()).toBe('500px');
  await act(async () => control.setClear(true)); expect(minHeight()).toBe('');
});

test('an empty tab still reserves rows, a hidden list keeps its height, and a new width drops the old floor at once', async () => {
  await act(async () => root.render(React.createElement(List)));
  await act(async () => { control.show(true); control.setEmpty(true); });
  size.height = 100; await act(async () => { control.load(false); control.setRows(6); });
  expect(minHeight()).toBe('240px'); // 6 rows of the 40px assumed until a row is seen
  size.width = 0; await fire(); expect(minHeight()).toBe('240px'); // another tab is open
  size.width = 400; await fire(); expect(minHeight()).toBe('240px');
  await act(async () => { control.setEmpty(false); control.setRows(0); }); size.height = 600; await fire(); expect(minHeight()).toBe('600px');
  size.width = 700; size.height = 300; await fire(); expect(minHeight()).toBe('300px');
});
