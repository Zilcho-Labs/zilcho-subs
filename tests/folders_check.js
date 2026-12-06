// Checks the folder-card rules in folders.js without a browser.
// Usage: node tests/folders_check.js <static folder>. Prints "ok" or throws.
const vm = require('vm'), fs = require('fs'), path = require('path'), assert = require('assert');
const ctx = vm.createContext({ console, Set, Map, Math, JSON, Number, String, Array, Object });
vm.runInContext(fs.readFileSync(path.join(process.argv[2], 'folders.js'), 'utf8'), ctx);
const same = (a, b) => assert.strictEqual(JSON.stringify(a), JSON.stringify(b));
// top-level consts are not properties of the context, so ask the script for them
Object.assign(ctx, vm.runInContext('({folderState,folderNeed,folderCounts,fileDone,shownFolders,hiddenText,confirmText})', ctx));
const F = (colour, more = {}) => ({ colour, videos: 0, videos_done: 0, songs: 0, songs_done: 0, active: 0, failed: 0, unchecked: 0, ...more });

same(ctx.folderState(F('green', { videos: 1, videos_done: 1 })), 'All done');
same(ctx.folderState(F('blue')), 'Some done');
same(ctx.folderState(F('grey')), 'None yet');
same(ctx.folderState(F('yellow')), 'Waiting in the queue');
same(ctx.folderState(F('red')), 'A problem');
same(ctx.folderState(undefined), 'No videos or songs');
same(ctx.folderState(undefined, true), 'Counting…');
same(ctx.folderNeed(F('blue', { videos: 5, videos_done: 3, songs: 2, songs_done: 1 })), '2 videos need subtitles, 1 song needs lyrics');
same(ctx.folderNeed(F('green', { videos: 2, videos_done: 2 })), 'Nothing to add');
same(ctx.folderNeed(F('red', { videos: 2, videos_done: 1, failed: 1 })), '1 file failed');
same(ctx.folderCounts(F('blue', { videos: 5, videos_done: 3, songs: 1 })), '5 videos, 3 done · 1 song, 0 done');
same(ctx.folderCounts(undefined), '');

assert.ok(ctx.fileDone({ kind: 'video', status: { subs: ['en'], missing: [] } }));
assert.ok(!ctx.fileDone({ kind: 'video', status: { subs: ['en'], missing: ['es'] } }));
assert.ok(ctx.fileDone({ kind: 'song', status: { lyrics: true } }));
assert.ok(!ctx.fileDone({ kind: 'song', status: { lyrics: false } }));
assert.ok(ctx.fileDone({ kind: 'song', status: { lyrics: false, instrumental: true } }));
assert.ok(!ctx.fileDone({ kind: 'subtitle' }));

const entries = [{ path: 'a', name: 'a' }, { path: 'b', name: 'b' }];
const data = { a: F('green'), b: F('blue') };
same(ctx.shownFolders(entries, data, false), { folders: entries, hidden: 0 });
same(ctx.shownFolders(entries, data, true), { folders: [entries[1]], hidden: 1 });
same(ctx.hiddenText(0, 0), '');
same(ctx.hiddenText(1, 2), '1 completed folder and 2 completed files hidden');
same(ctx.confirmText({ videos: 2, songs: 1, already: 3 }), 'Queue subtitles for 2 videos and lyrics for 1 song? (3 already in the queue.) Nothing that is already there is replaced.');
// CPU threads: only what is possible, the suggestion marked, and a saved number that is too big
const app = fs.readFileSync(path.join(process.argv[2], 'app.js'), 'utf8');
const part = app.slice(app.indexOf('function cpuChoices'), app.indexOf('function fillCpuThreads'));
const cpu = vm.createContext({ Array });
vm.runInContext(part, cpu);
const two = { host: 8, available: 2, limited: true, recommended: 2 };
same(cpu.cpuChoices(two), [{ value: 1, label: '1 thread' }, { value: 2, label: '2 threads (recommended)' }]);
assert.ok(cpu.cpuNote(two, 2).includes('offers 8 threads, but this container is limited to 2'));
assert.ok(!cpu.cpuNote(two, 2).includes('saved choice'));
assert.ok(cpu.cpuNote(two, 6).includes('saved choice of 6'));
assert.ok(cpu.cpuNote({ host: 8, available: 8, limited: false, recommended: 4 }, 2).startsWith('This server offers 8 threads.'));
console.log('ok');
// word timing for whole folders
Object.assign(ctx, vm.runInContext('({wordsLines,wordsCount})', ctx));
const found = { time: 14, missing: 5, done: 22, other: 1, already: 2 };
same(ctx.wordsLines(found), ['14 songs have line-by-line lyrics: they will be timed.', '5 songs have no lyrics.',
  '22 songs already have word timing: left alone.', '1 song has lyrics without line times: left alone.', '2 songs are already in the queue.']);
same(ctx.wordsLines({ time: 1, missing: 0, done: 0, other: 0, already: 0 }), ['1 song has line-by-line lyrics: it will be timed.']);
same(ctx.wordsCount(found, false), 14);
same(ctx.wordsCount(found, true), 19);
console.log('ok words');
