"use strict";

//  Интерфейс мельницы
//  здесь только рисуем позицию и отправляем клики как команды.


// Точки доски орядок как в engine/morris.py
const POINT_NAMES = [
  "a7", "d7", "g7", "g4", "g1", "d1", "a1", "a4",   // внешний квадрат
  "b6", "d6", "f6", "f4", "f2", "d2", "b2", "b4",   // средний
  "c5", "d5", "e5", "e4", "e3", "d3", "c3", "c4",   // внутренний
];
// Координаты на SVG-доске 800x800: столбцы a-g и строки 1-7 идут с шагом 100
const POS = POINT_NAMES.map((name) => ({
  x: 100 + (name.charCodeAt(0) - 97) * 100,
  y: 700 - (Number(name[1]) - 1) * 100,
}));

const EVAL_DEPTH = 3;   // глубина поиска для шкалы оценки

//  Элементы страницы
const $ = (id) => document.getElementById(id);
const titleEl = $("title");
const boardSvg = $("board");
const barBox = $("bar-box");
const barWhite = $("bar-white");
const barValue = $("bar-value");
const btnNew = $("btn-new");
const btnBack = $("btn-back");
const btnForward = $("btn-forward");
const btnHint = $("btn-hint");
const btnAi = $("btn-ai");
const modeSelect = $("mode");
const levelSelect = $("level");
const showEval = $("show-eval");

//Состояние 
let worker = null;
let ready = false;       // движок загружен
let busy = false;        // идёт расчёт (компьютер думает)
let view = null;         // последняя позиция, пришедшая из Python
let selected = null;     // выбранная своя фишка (при перемещении)
let pending = null;      // ходы с мельницей, ждём выбора снимаемой фишки
let hint = null;         // ход-подсказка
let hintText = "";
let saved = false;       // эта партия уже сохранена в БД
let evalToken = 0;       // чтобы старый ответ шкалы не перезаписал новый

// Разбор ходаход - массив из Python
// ["put", to, remove]  или  ["move", from, to, remove]
const fromOf = (m) => (m[0] === "put" ? null : m[1]);
const toOf = (m) => (m[0] === "put" ? m[1] : m[2]);
const removeOf = (m) => m[m.length - 1];

const humanSide = () => Number(modeSelect.value);   // 0 - вдвоём, 1 - белые, -1 - чёрные
const depth = () => Number(levelSelect.value);
const isHumanTurn = () => humanSide() === 0 || view.turn === humanSide();

//Связь с worker
let nextId = 1;
const waiting = new Map();

function call(cmd, ...args) {
  return new Promise((resolve, reject) => {
    if (!worker) {
      reject(new Error("Движок не запущен"));
      return;
    }
    const id = nextId++;
    waiting.set(id, { resolve, reject });
    worker.postMessage({ id: id, cmd: cmd, args: args });
  });
}

function startWorker() {
  worker = new Worker("worker.js");
  worker.onmessage = (event) => {
    const data = event.data;
    if (data.ready) {
      onReady();
    } else if (data.fatal) {
      fatal("Не удалось загрузить движок: " + data.fatal);
    } else {
      const entry = waiting.get(data.id);
      waiting.delete(data.id);
      if (!entry) return;
      if (data.error) entry.reject(new Error(data.error));
      else entry.resolve(data.result);
    }
  };
  worker.onerror = (event) => fatal("Ошибка worker: " + event.message);
}

function fatal(text) {
  titleEl.textContent = text;
  titleEl.classList.add("error");
  ready = false;
  updateControls();
}

function showError(err) {
  console.error(err);
  const lines = String(err.message || err).split("\n").filter(Boolean);
  titleEl.textContent = "Ошибка: " + lines[lines.length - 1];
}

// Рисование доски
const SVG_NS = "http://www.w3.org/2000/svg";
const pieceEls = [];
const markEls = [];

function el(tag, attrs, parent) {
  const node = document.createElementNS(SVG_NS, tag);
  for (const key in attrs) node.setAttribute(key, attrs[key]);
  if (parent) parent.appendChild(node);
  return node;
}

function buildBoard() {
  // три квадрата
  el("rect", { x: 100, y: 100, width: 600, height: 600, class: "line" }, boardSvg);
  el("rect", { x: 200, y: 200, width: 400, height: 400, class: "line" }, boardSvg);
  el("rect", { x: 300, y: 300, width: 200, height: 200, class: "line" }, boardSvg);
  // линии через середины сторон
  const cross = [[400, 100, 400, 300], [400, 500, 400, 700], [100, 400, 300, 400], [500, 400, 700, 400]];
  for (const [x1, y1, x2, y2] of cross) {
    el("line", { x1: x1, y1: y1, x2: x2, y2: y2, class: "line" }, boardSvg);
  }
  // подписи: буквы снизу, цифры слева (как на шашечной доске)
  for (let i = 0; i < 7; i++) {
    const letter = el("text", { x: 100 + i * 100, y: 765, class: "label" }, boardSvg);
    letter.textContent = String.fromCharCode(97 + i);
    const digit = el("text", { x: 45, y: 700 - i * 100, class: "label" }, boardSvg);
    digit.textContent = String(i + 1);
  }
  // точки: пятнышко, фишка, кольцо-отметка и невидимая область для клика
  for (let p = 0; p < 24; p++) {
    const { x, y } = POS[p];
    el("circle", { cx: x, cy: y, r: 10, class: "spot" }, boardSvg);
    pieceEls.push(el("circle", { cx: x, cy: y, r: 38, class: "piece none" }, boardSvg));
    markEls.push(el("circle", { cx: x, cy: y, r: 46, class: "mark" }, boardSvg));
    const hit = el("circle", { cx: x, cy: y, r: 50, class: "hit" }, boardSvg);
    hit.addEventListener("click", () => onPointClick(p));
  }
}

function render() {
  if (!view) return;

  // отметки на точках (каждая следующая перекрывает предыдущую)
  const marks = POINT_NAMES.map(() => "");
  const mark = (p, cls) => {
    if (p !== null && p !== undefined) marks[p] = cls;
  };
  if (view.last_move) {
    mark(fromOf(view.last_move), "last");
    mark(toOf(view.last_move), "last");
    mark(removeOf(view.last_move), "removed");
  }
  if (hint) {
    mark(fromOf(hint), "hint");
    mark(toOf(hint), "hint");
    mark(removeOf(hint), "hint");
  }
  if (selected !== null) {
    mark(selected, "sel");
    for (const m of view.moves) {
      if (fromOf(m) === selected) mark(toOf(m), "target");
    }
  }
  if (pending) {
    mark(toOf(pending[0]), "target");
    for (const m of pending) mark(removeOf(m), "capture");
  }

  for (let p = 0; p < 24; p++) {
    const v = view.board[p];
    const kind = v === 1 ? "white" : v === -1 ? "black" : "none";
    pieceEls[p].setAttribute("class", "piece " + kind);
    markEls[p].setAttribute("class", "mark " + marks[p]);
  }

  titleEl.classList.remove("error");
  titleEl.textContent = titleText();
  $("count-white").textContent = "Белые: в руке " + view.hand[0] + " · на доске " + view.on_board[0];
  $("count-black").textContent = "Чёрные: в руке " + view.hand[1] + " · на доске " + view.on_board[1];

  const texts = view.move_texts;
  if (hint) $("last-text").textContent = "Подсказка: " + hintText;
  else if (texts.length) $("last-text").textContent = "Ход: " + texts[texts.length - 1];
  else $("last-text").textContent = "—";

  // список ходов парами: "1. d6 d2"
  let rows = [];
  for (let i = 0; i < texts.length; i += 2) {
    rows.push(i / 2 + 1 + ". " + texts[i] + (texts[i + 1] ? " " + texts[i + 1] : ""));
  }
  const historyEl = $("history");
  historyEl.textContent = rows.length ? rows.join("\n") : "—";
  historyEl.style.whiteSpace = "pre-line";
  historyEl.scrollTop = historyEl.scrollHeight;

  if (!view.over) saved = false;
  updateControls();
}

function titleText() {
  if (view.over) return view.result_text;
  if (pending) return "Мельница! Выберите фишку соперника, которую снять";
  const who = view.turn === 1 ? "белых" : "чёрных";
  const phase = { place: "расстановка", move: "перемещение", fly: "полёт" }[view.phase];
  return "Ход " + who + " · " + phase;
}

function updateControls() {
  const locked = busy || !ready;
  btnNew.disabled = locked;
  btnBack.disabled = locked || !view || !view.can_back;
  btnForward.disabled = locked || !view || !view.can_forward;
  btnHint.disabled = locked || !view || view.over;
  btnAi.disabled = locked || !view || view.over;
}

function setBusy(flag, text) {
  busy = flag;
  if (flag && text) titleEl.textContent = text;
  updateControls();
}

// Шкала оценки
function setBar(value) {
  if (value === null) {
    barBox.classList.add("off");
    barWhite.style.height = "50%";
    barValue.textContent = "—";
    return;
  }
  barBox.classList.remove("off");
  barWhite.style.height = ((1 + value) / 2) * 100 + "%";   // белая часть растёт сверху вниз
  barValue.textContent = (value > 0 ? "+" : "") + value.toFixed(2);
}

async function updateEval() {
  const token = ++evalToken;
  if (!showEval.checked) {
    setBar(null);
    return;
  }
  try {
    const result = await call("evaluate", EVAL_DEPTH);
    if (token === evalToken) setBar(result.bar);
  } catch (err) {
    console.error(err);
  }
}

//Клики по доске
function clearSelection() {
  selected = null;
  pending = null;
  hint = null;
}

async function onPointClick(p) {
  if (!ready || !view || busy || view.over || !isHumanTurn()) return;
  hint = null;

  // Ждём выбора снимаемой фишки
  if (pending) {
    const choice = pending.find((m) => removeOf(m) === p);
    if (choice) {
      await play(choice);
    } else {
      pending = null;
      selected = null;
      render();
    }
    return;
  }

  if (view.phase === "place") {
    await chooseAmong(view.moves.filter((m) => toOf(m) === p));
    return;
  }

  // перемещение или полёт
  if (selected === p) {
    selected = null;
    render();
    return;
  }
  if (selected !== null) {
    const candidates = view.moves.filter((m) => fromOf(m) === selected && toOf(m) === p);
    if (candidates.length) {
      await chooseAmong(candidates);
      return;
    }
  }
  selected = view.moves.some((m) => fromOf(m) === p) ? p : null;
  render();
}

// Если ход один, делаем его. Если их несколько (разные снимаемые фишки), просим выбрать.
async function chooseAmong(candidates) {
  if (candidates.length === 0) {
    render();
    return;
  }
  if (candidates.length === 1) {
    await play(candidates[0]);
    return;
  }
  pending = candidates;
  render();
}

//Ходы
async function play(move) {
  clearSelection();
  try {
    view = await call("make_move", JSON.stringify(move));
  } catch (err) {
    showError(err);
    return;
  }
  render();
  updateEval();
  await afterMove();
}

async function afterMove() {
  if (!view) return;
  if (view.over) {
    await saveFinished();
    return;
  }
  if (humanSide() !== 0 && view.turn !== humanSide()) {
    await computerMove();
  }
}

async function computerMove() {
  if (!view || view.over || busy) return;
  setBusy(true, "Компьютер думает…");
  try {
    const result = await call("best_move", depth());
    clearSelection();
    view = await call("make_move", JSON.stringify(result.move));
  } catch (err) {
    setBusy(false);
    showError(err);
    return;
  }
  setBusy(false);
  render();
  updateEval();
  await afterMove();
}

async function showHint() {
  if (!view || view.over || busy) return;
  setBusy(true, "Считаю подсказку…");
  try {
    const result = await call("best_move", depth());
    selected = null;
    pending = null;
    hint = result.move;
    hintText = result.text;
  } catch (err) {
    setBusy(false);
    showError(err);
    return;
  }
  setBusy(false);
  render();
}

async function newGame() {
  if (busy || !ready) return;
  clearSelection();
  saved = false;
  try {
    view = await call("new_game");
  } catch (err) {
    showError(err);
    return;
  }
  render();
  updateEval();
  await afterMove();   // если человек играет чёрными, первым ходит компьютер
}

async function goBack() {
  if (busy) return;
  clearSelection();
  view = await call("back");
  // против компьютера откатываем до своего хода
  if (humanSide() !== 0 && view.turn !== humanSide() && view.can_back) view = await call("back");
  render();
  updateEval();
}

async function goForward() {
  if (busy) return;
  clearSelection();
  view = await call("forward");
  if (humanSide() !== 0 && view.turn !== humanSide() && view.can_forward) view = await call("forward");
  render();
  updateEval();
}

//Сохранение партий
async function saveFinished() {
  if (saved) return;
  saved = true;
  const modeNames = { "0": "вдвоём", "1": "человек белыми", "-1": "человек чёрными" };
  await saveGame({
    date: new Date().toISOString(),
    mode: modeNames[modeSelect.value],
    level: depth(),
    moves: view.move_texts.slice(),
    result: view.winner,
    result_text: view.result_text,
  });
  refreshCount();
}

async function refreshCount() {
  $("saved-count").textContent = String(await countGames());
}

//Запуск
function onReady() {
  ready = true;
  newGame();
  refreshCount();
}

btnNew.addEventListener("click", newGame);
btnBack.addEventListener("click", goBack);
btnForward.addEventListener("click", goForward);
btnHint.addEventListener("click", showHint);
btnAi.addEventListener("click", computerMove);
modeSelect.addEventListener("change", () => {
  if (ready && !busy) afterMove();   // если теперь очередь компьютера, он сразу ходит
});
showEval.addEventListener("change", updateEval);
$("btn-export").addEventListener("click", exportGames);
$("btn-clear").addEventListener("click", async () => {
  if (confirm("Удалить все сохранённые партии мельницы?")) {
    await clearGames();
    refreshCount();
  }
});

buildBoard();
updateControls();

if (location.protocol === "file:") {
  fatal("Откройте страницу через локальный сервер: в папке проекта выполните  python -m http.server  " +
        "и перейдите на http://localhost:8000/web/morris/");
} else {
  startWorker();
}
