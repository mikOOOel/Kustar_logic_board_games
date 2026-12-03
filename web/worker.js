"use strict";

// Web Worker: здесь в фоне живёт Python (Pyodide) с движком мельницы.
// Страница (app.js) шлёт сюда команды, worker вызывает функции из engine/morris_api.py
// и возвращает ответ. Так тяжёлые вычисления не подвешивают страницу.

importScripts("https://cdn.jsdelivr.net/pyodide/v0.26.4/full/pyodide.js");

// Python-файлы движка (лежат в папке engine/ на два уровня выше этого файла)
const PY_FILES = ["morris.py", "morris_eval.py", "morris_search.py", "morris_api.py"];

// Команды, которые разрешено вызывать со страницы
const COMMANDS = ["new_game", "get_view", "make_move", "best_move", "evaluate", "back", "forward"];

let api = null;

async function init() {
  const pyodide = await loadPyodide();
  for (const name of PY_FILES) {
    const url = new URL("../../engine/" + name, self.location.href);
    const response = await fetch(url);
    if (!response.ok) {
      throw new Error("Не удалось загрузить " + name + " (" + response.status + ")");
    }
    pyodide.FS.writeFile("/home/pyodide/" + name, await response.text());
  }
  pyodide.runPython("import sys\nif '/home/pyodide' not in sys.path:\n    sys.path.insert(0, '/home/pyodide')");
  api = pyodide.pyimport("morris_api");
}

const ready = init();
ready
  .then(() => self.postMessage({ ready: true }))
  .catch((err) => self.postMessage({ fatal: String(err) }));

self.onmessage = async (event) => {
  const { id, cmd, args } = event.data;
  try {
    await ready;
    if (!COMMANDS.includes(cmd)) {
      throw new Error("Неизвестная команда: " + cmd);
    }
    const text = api[cmd](...(args || []));   // Python возвращает строку JSON
    self.postMessage({ id: id, result: JSON.parse(text) });
  } catch (err) {
    self.postMessage({ id: id, error: String(err) });
  }
};
