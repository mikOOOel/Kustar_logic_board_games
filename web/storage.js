"use strict";

// Хранение партий в браузере (IndexedDB через Dexie.js).
//
// Схема сразу рассчитана на несколько игр: у каждой записи есть поле game
// ("morris", позже "checkers"). Тогда при сборке сайта партии обеих игр лягут
// в одну таблицу, и ничего переделывать не придётся.
//
// Запись партии:
//   { game, date, mode, level, moves: ["d6", "d2", ...], result: 1 | -1 | 0, result_text }

const GAME_ID = "morris";

let db = null;
if (typeof Dexie !== "undefined") {
  db = new Dexie("board-games");
  db.version(1).stores({ games: "++id, game, date" });
}

async function saveGame(record) {
  if (!db) return false;
  try {
    await db.games.add(Object.assign({ game: GAME_ID }, record));
    return true;
  } catch (err) {
    console.error("Не удалось сохранить партию:", err);
    return false;
  }
}

async function countGames() {
  if (!db) return 0;
  try {
    return await db.games.where("game").equals(GAME_ID).count();
  } catch (err) {
    console.error(err);
    return 0;
  }
}

async function exportGames() {
  if (!db) return;
  const games = await db.games.where("game").equals(GAME_ID).toArray();
  const blob = new Blob([JSON.stringify(games, null, 2)], { type: "application/json" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = "morris-games.json";
  link.click();
  URL.revokeObjectURL(link.href);
}

async function clearGames() {
  if (!db) return;
  await db.games.where("game").equals(GAME_ID).delete();
}
