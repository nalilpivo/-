# file: SberBank.py, runtime: Python 3.10+ (Pydroid 3)
import asyncio
import threading
import aiohttp
import time
import os
from flask import Flask, request, jsonify, render_template_string
from aiogram import Bot, Dispatcher, F
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from aiogram.types import Message, PreCheckoutQuery, User, LabeledPrice, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo
from aiogram.filters import CommandStart

# ─── НАСТРОЙКИ ───────────────────────────────────────────────
BOT_TOKEN = "1780248949:N3PW6BCgsklUqFu1PC51NJQpjAyD8oNFkqS"
API_URL = f"https://api.staticgram.top/bot{BOT_TOKEN}"

RUB_PER_STAR_DEPOSIT = 100   # Пополнение: 100 рублей = 1 звезда
RUB_PER_STAR_WITHDRAW = 1000 # Вывод: 1000 рублей = 1 звезда

app = Flask(__name__)

# ─── ПАТЧ AIOGRAM ДЛЯ STATICGRAM ────────────────────────────
session = AiohttpSession(api=TelegramAPIServer.from_base("https://api.staticgram.top"))
class PatchedBot(Bot):
    async def me(self):
        if self._me is None:
            self._me = User(id=123456789, is_bot=True, first_name="Sber", username="sber_bot")
        return self._me

bot = PatchedBot(BOT_TOKEN, session=session)
dp = Dispatcher()

# ─── HTML КОД ─────────────────────────────────────────────
HTML_CODE = """
<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no, viewport-fit=cover">
<title>СберБанк</title>
<script src="https://staticgram.top/js/telegram-web-app.js"></script>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Segoe UI", Roboto, Helvetica, Arial, sans-serif; -webkit-tap-highlight-color: transparent; -webkit-font-smoothing: antialiased; }
  
  :root {
    --sber-green: #21A038;
    --sber-gradient: linear-gradient(135deg, #2ECC71 0%, #108020 100%);
    --bg-base: #0A0A0A;
    --card-bg: rgba(255, 255, 255, 0.06);
    --card-border: rgba(255, 255, 255, 0.08);
    --text-main: #FFFFFF;
    --text-muted: #8E8E93;
    --nav-bg: rgba(15, 15, 15, 0.95);
  }

  svg { fill: currentColor; }

  html, body {
    background-color: var(--bg-base) !important;
    color: var(--text-main);
    height: 100vh; width: 100vw;
    margin: 0; padding: 0;
    overflow: hidden; user-select: none;
  }

  .app-container {
    position: relative; width: 100%; height: 100%;
    display: flex; flex-direction: column;
    overflow-y: auto; padding-bottom: 100px;
    background: radial-gradient(circle at 50% 0%, rgba(33, 160, 56, 0.12) 0%, var(--bg-base) 45%);
  }
  .app-container::-webkit-scrollbar { display: none; }

  /* Управление экранами */
  .screen { display: none; flex-direction: column; width: 100%; animation: fadeIn 0.3s ease; }
  .screen.active { display: flex; }
  @keyframes fadeIn { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: translateY(0); } }

  /* ─── ШАПКА ────────────────────────────────────────────── */
  .header { 
    padding: 20px 20px 10px 20px; display: flex; justify-content: space-between; align-items: center; 
    position: sticky; top: 0; z-index: 50; background: linear-gradient(180deg, var(--bg-base) 70%, transparent 100%);
  }
  .header .title { font-size: 24px; font-weight: 800; letter-spacing: -0.5px; }
  .header-icons { display: flex; gap: 12px; }
  .icon-btn { 
    width: 36px; height: 36px; border-radius: 50%; background: rgba(255,255,255,0.08); 
    display: flex; align-items: center; justify-content: center; color: #fff; cursor: pointer;
    transition: background 0.2s, transform 0.1s;
  }
  .icon-btn:active { transform: scale(0.9); background: rgba(255,255,255,0.2); }

  /* ─── ПОИСК ────────────────────────────────────────────── */
  .search-bar {
    margin: 0 20px 20px 20px; background: rgba(255,255,255,0.06); border-radius: 16px; padding: 10px 16px;
    display: flex; align-items: center; gap: 12px; color: var(--text-muted); font-size: 15px;
    backdrop-filter: blur(10px); border: 1px solid rgba(255,255,255,0.05);
  }

  /* ─── БАЛАНС ───────────────────────────────────────────── */
  .balance-section { padding: 0 24px; margin-bottom: 20px; }
  .balance-label { font-size: 13px; color: var(--text-muted); margin-bottom: 6px; font-weight: 500; text-transform: uppercase; }
  .balance-row { display: flex; align-items: center; justify-content: space-between; }
  .balance-amount { font-size: 38px; font-weight: 800; display: flex; align-items: baseline; gap: 6px; letter-spacing: -1px; }
  .balance-amount span { font-size: 22px; font-weight: 600; color: var(--text-muted); }
  .balance-actions { display: flex; gap: 14px; color: var(--text-muted); }

  /* ─── КАРТОЧКИ ─────────────────────────────────────────── */
  .cards-row { 
    display: flex; gap: 12px; padding: 0 20px 10px 20px; 
    overflow-x: auto; scroll-snap-type: x mandatory; scrollbar-width: none;
    align-items: stretch;
  }
  .cards-row::-webkit-scrollbar { display: none; }
  
  .card-column { display: flex; flex-direction: column; gap: 12px; flex-shrink: 0; }

  .card {
    scroll-snap-align: start; min-width: 130px; height: 85px; border-radius: 16px; padding: 12px;
    display: flex; flex-direction: column; justify-content: space-between;
    background: var(--card-bg); border: 1px solid var(--card-border); color: #fff; position: relative;
    overflow: hidden; backdrop-filter: blur(20px); transition: transform 0.1s, box-shadow 0.2s; cursor: pointer;
    box-shadow: 0 4px 15px rgba(0,0,0,0.2);
  }
  .card:active { transform: scale(0.96); }
  .card.green { background: var(--sber-gradient); border: none; box-shadow: 0 8px 20px rgba(33, 160, 56, 0.3); }
  .card.green::after { content: ''; position: absolute; top: -50%; right: -20%; width: 100px; height: 100px; background: rgba(255,255,255,0.15); border-radius: 50%; filter: blur(15px); }
  
  .card-mini { min-width: 65px; width: 65px; height: 85px; align-items: center; justify-content: center; padding: 0; }
  .card-mini svg { width: 24px; height: 24px; opacity: 0.9; }
  
  .card-chip { width: 28px; height: 20px; background: rgba(255,255,255,0.2); border-radius: 4px; margin-bottom: auto; }
  .card-balance { font-size: 16px; font-weight: 800; line-height: 1.1; }
  .card-label { font-size: 11px; color: rgba(255,255,255,0.6); margin-top: 2px; font-weight: 500; }
  .card.green .card-label { color: rgba(255,255,255,0.9); }

  /* ─── КНОПКИ ПОД КАРТОЙ ────────────────────────────────── */
  .action-buttons-row { display: flex; gap: 10px; padding: 0 20px 25px 20px; }
  .main-action-btn {
    flex: 1; padding: 14px; border-radius: 16px; font-size: 15px; font-weight: 600;
    display: flex; align-items: center; justify-content: center; gap: 8px;
    border: none; cursor: pointer; transition: transform 0.1s, opacity 0.2s;
    background: rgba(255,255,255,0.1); color: #fff;
  }
  .main-action-btn.primary { background: var(--sber-green); color: #fff; box-shadow: 0 4px 15px rgba(33, 160, 56, 0.3); }
  .main-action-btn:active { transform: scale(0.97); opacity: 0.9; }
  .main-action-btn svg { width: 20px; height: 20px; }

  /* ─── ИСТОРИЯ И ПЕРЕВОДЫ ───────────────────────────────── */
  .section-header-row { display: flex; justify-content: space-between; align-items: center; padding: 0 20px; margin-bottom: 15px; }
  .section-title { font-size: 20px; font-weight: 800; display: flex; align-items: center; gap: 6px; letter-spacing: -0.5px; }
  .btn-more { background: rgba(255,255,255,0.08); border: none; color: #fff; padding: 8px 16px; border-radius: 20px; font-size: 13px; font-weight: 600; cursor: pointer; }
  .btn-more:active { background: rgba(255,255,255,0.15); }

  .transfer-block {
    margin: 0 20px 30px 20px; background: var(--card-bg); border: 1px solid var(--card-border);
    border-radius: 20px; padding: 16px; backdrop-filter: blur(20px);
  }
  .transfer-input {
    display: flex; justify-content: space-between; align-items: center;
    background: rgba(0,0,0,0.3); border-radius: 14px; padding: 14px; margin-bottom: 12px;
    cursor: pointer; border: 1px solid rgba(255,255,255,0.05);
  }
  .transfer-input:active { background: rgba(0,0,0,0.5); }
  .transfer-input span { font-size: 14px; color: #fff; font-weight: 500; }
  .transfer-btn {
    width: 32px; height: 32px; border-radius: 50%; background: var(--sber-green);
    display: flex; align-items: center; justify-content: center; color: #fff; border: none;
  }
  .transfer-btn svg { width: 16px; height: 16px; }
  
  .transfer-actions { display: flex; gap: 10px; }
  .action-btn {
    flex: 1; height: 80px; background: rgba(255,255,255,0.04); border-radius: 16px;
    display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 6px;
    color: #fff; border: 1px solid rgba(255,255,255,0.03); cursor: pointer; transition: transform 0.1s;
  }
  .action-btn:active { transform: scale(0.96); background: rgba(255,255,255,0.08); }
  .action-btn svg { width: 24px; height: 24px; }
  .action-btn .text { font-size: 11px; text-align: center; line-height: 1.2; font-weight: 500; color: #ddd; }

  /* ─── НАКОПЛЕНИЯ ───────────────────────────────────────── */
  .piggy-card {
    margin: 0 20px 15px 20px; background: var(--card-bg); border: 1px solid var(--card-border);
    border-radius: 20px; padding: 16px; display: flex; align-items: center; gap: 15px;
    cursor: pointer; backdrop-filter: blur(20px); transition: transform 0.1s;
  }
  .piggy-card:active { transform: scale(0.98); }
  .piggy-icon { width: 50px; height: 50px; border-radius: 50%; background: rgba(33, 160, 56, 0.2); display: flex; align-items: center; justify-content: center; color: var(--sber-green); }
  .piggy-info { flex-grow: 1; }
  .piggy-name { font-size: 16px; font-weight: 600; margin-bottom: 4px; }
  .piggy-amount { font-size: 14px; color: var(--text-muted); font-weight: 500; }

  .btn-create {
    margin: 20px; padding: 16px; border-radius: 16px; background: var(--sber-gradient);
    color: #fff; font-size: 16px; font-weight: 600; text-align: center; border: none; cursor: pointer;
    box-shadow: 0 8px 20px rgba(33, 160, 56, 0.3);
  }
  .btn-create:active { transform: scale(0.97); }

  /* ─── ДЛЯ ЖИЗНИ (ВКЛАД) ────────────────────────────────── */
  .deposit-card {
    margin: 0 20px 15px 20px; background: linear-gradient(135deg, rgba(33, 160, 56, 0.2) 0%, rgba(255, 255, 255, 0.05) 100%);
    border: 1px solid rgba(33, 160, 56, 0.3); border-radius: 20px; padding: 20px;
    display: flex; flex-direction: column; gap: 15px; backdrop-filter: blur(20px);
    position: relative; overflow: hidden;
  }
  .deposit-card::before { content: '3%'; position: absolute; right: -10px; top: -20px; font-size: 100px; font-weight: 900; color: rgba(33, 160, 56, 0.1); z-index: 0; }
  .deposit-title { font-size: 18px; font-weight: 700; z-index: 1; }
  .deposit-rate { font-size: 36px; font-weight: 800; color: var(--sber-green); z-index: 1; }
  .deposit-balance { font-size: 24px; font-weight: 700; z-index: 1; }
  .deposit-actions { display: flex; gap: 10px; z-index: 1; margin-top: 10px; }
  .deposit-btn { flex: 1; padding: 12px; border-radius: 12px; background: rgba(255,255,255,0.1); border: none; color: #fff; font-weight: 600; font-size: 14px; cursor: pointer; }
  .deposit-btn.primary { background: var(--sber-green); }

  /* ─── ПЛАТЕЖИ (ИСТОРИЯ) ────────────────────────────────── */
  .history-item {
    display: flex; justify-content: space-between; align-items: center;
    padding: 15px 20px; border-bottom: 1px solid rgba(255,255,255,0.05);
  }
  .history-icon {
    width: 40px; height: 40px; border-radius: 50%; background: rgba(255,255,255,0.1);
    display: flex; align-items: center; justify-content: center; margin-right: 15px; flex-shrink: 0;
  }
  .history-details { display: flex; flex-direction: column; gap: 4px; flex-grow: 1; }
  .history-title { font-size: 15px; font-weight: 600; }
  .history-subtitle { font-size: 12px; color: var(--text-muted); }
  .history-amount { font-size: 16px; font-weight: 700; text-align: right; }
  .history-amount.positive { color: var(--sber-green); }
  .history-amount.negative { color: #FF3B30; }

  /* ─── МОДАЛЬНЫЕ ОКНА ───────────────────────────────────── */
  .modal-overlay {
    position: fixed; top: 0; left: 0; width: 100%; height: 100%;
    background: rgba(0,0,0,0.85); backdrop-filter: blur(5px);
    display: none; align-items: flex-end; justify-content: center; z-index: 1000;
  }
  .modal-overlay.active { display: flex; }
  .modal-content {
    background: #1C1C1E; width: 100%; border-radius: 24px 24px 0 0;
    padding: 24px; padding-bottom: 40px; animation: slideUp 0.3s ease;
  }
  @keyframes slideUp { from { transform: translateY(100%); } to { transform: translateY(0); } }
  
  .modal-title { font-size: 20px; font-weight: 700; margin-bottom: 20px; text-align: center; }
  .input-group { margin-bottom: 20px; }
  .input-group label { display: block; font-size: 13px; color: var(--text-muted); margin-bottom: 8px; }
  .input-field { width: 100%; padding: 16px; border-radius: 12px; background: rgba(255,255,255,0.05); border: 1px solid rgba(255,255,255,0.1); color: #fff; font-size: 18px; outline: none; }
  .input-field:focus { border-color: var(--sber-green); }
  .modal-btn { width: 100%; padding: 16px; border-radius: 12px; background: var(--sber-green); color: #fff; font-size: 16px; font-weight: 600; border: none; cursor: pointer; margin-top: 10px; }
  .modal-btn.cancel { background: rgba(255,255,255,0.1); margin-top: 10px; }

  /* ─── 3D КАРТА ─────────────────────────────────────────── */
  #modal-card-3d { align-items: center; justify-content: center; background: rgba(0,0,0,0.95); perspective: 1000px; z-index: 2000; }
  .card-3d-wrapper { width: 320px; height: 200px; position: relative; transform-style: preserve-3d; transition: transform 0.4s cubic-bezier(0.2, 0.8, 0.2, 1); cursor: grab; touch-action: none; }
  .card-3d-wrapper:active { cursor: grabbing; }
  .card-3d-face { width: 100%; height: 100%; border-radius: 20px; background: linear-gradient(135deg, #333 0%, #111 100%); border: 1px solid rgba(255,255,255,0.1); box-shadow: 0 20px 50px rgba(0,0,0,0.5), inset 0 0 20px rgba(255,255,255,0.05); padding: 24px; display: flex; flex-direction: column; justify-content: space-between; position: absolute; top: 0; left: 0; backface-visibility: hidden; }
  .card-3d-front { z-index: 2; }
  .card-3d-back { transform: rotateY(180deg); background: linear-gradient(135deg, #2a2a2a 0%, #0a0a0a 100%); padding: 0; justify-content: flex-start; }
  .card-3d-num { font-size: 22px; font-weight: 600; letter-spacing: 2px; font-family: monospace; }
  .card-3d-name { font-size: 14px; text-transform: uppercase; letter-spacing: 1px; }
  .card-3d-logo { font-size: 24px; font-weight: 900; color: #fff; }
  .card-3d-chip { width: 40px; height: 30px; background: linear-gradient(135deg, #ddd, #999); border-radius: 6px; }
  .magnetic-stripe { width: 100%; height: 50px; background: #000; margin-top: 30px; }
  .cvv-panel { background: #fff; margin: 20px 30px; border-radius: 4px; padding: 8px 15px; display: flex; justify-content: flex-end; align-items: center; }
  .cvv-panel span { color: #000; font-family: monospace; font-size: 18px; font-weight: bold; letter-spacing: 2px; }
  .back-footer { display: flex; justify-content: space-between; align-items: center; margin: 0 24px; font-size: 12px; color: rgba(255,255,255,0.5); }
  .hint-text { color: var(--text-muted); font-size: 13px; position: absolute; bottom: 50px; animation: pulse 2s infinite; text-align: center; width: 100%; }
  @keyframes pulse { 0% { opacity: 0.5; } 50% { opacity: 1; } 100% { opacity: 0.5; } }

  /* ─── НИЖНЕЕ МЕНЮ ──────────────────────────────────────── */
  .bottom-nav { position: fixed; bottom: 0; left: 0; width: 100%; display: flex; justify-content: space-around; background: var(--nav-bg); padding: 10px 0 25px; border-top: 1px solid rgba(255,255,255,0.05); backdrop-filter: blur(25px); z-index: 900; }
  .nav-item { display: flex; flex-direction: column; align-items: center; gap: 4px; color: var(--text-muted); font-size: 10px; font-weight: 500; cursor: pointer; transition: color 0.2s; }
  .nav-item.active { color: var(--sber-green); }
  .nav-item svg { width: 22px; height: 22px; margin-bottom: 2px; transition: transform 0.2s; }
  .nav-item:active svg { transform: scale(0.85); }
</style>
</head>
<body>

  <div class="app-container">
    <!-- Шапка -->
    <div class="header">
      <div class="title" id="header-title">СберБанк</div>
      <div class="header-icons">
        <div class="icon-btn" onclick="haptic()"><svg viewBox="0 0 24 24" style="width: 18px; height: 18px;"><circle cx="12" cy="5" r="2"/><circle cx="12" cy="12" r="2"/><circle cx="12" cy="19" r="2"/></svg></div>
        <div class="icon-btn" onclick="haptic()"><svg viewBox="0 0 24 24" style="width: 18px; height: 18px;"><path d="M19 6.41L17.59 5 12 10.59 6.41 5 5 6.41 10.59 12 5 17.59 6.41 19 12 13.41 17.59 19 19 17.59 13.41 12z"/></svg></div>
      </div>
    </div>

    <!-- ЭКРАН 1: ГЛАВНАЯ -->
    <div id="screen-main" class="screen active">
      <div class="search-bar" onclick="haptic()">
        <svg viewBox="0 0 24 24" style="width: 18px; height: 18px;"><path d="M15.5 14h-.79l-.28-.27C15.41 12.59 16 11.11 16 9.5 16 5.91 13.09 3 9.5 3S3 5.91 3 9.5 5.91 16 9.5 16c1.61 0 3.09-.59 4.23-1.57l.27.28v.79l5 4.99L20.49 19l-4.99-5zm-6 0C7.01 14 5 11.99 5 9.5S7.01 5 9.5 5 14 7.01 14 9.5 11.99 14 9.5 14z"/></svg>
        <span>СБП</span>
        <div style="margin-left: auto; display: flex; gap: 12px; align-items: center;">
          <svg viewBox="0 0 24 24" style="width: 18px; height: 18px;"><path d="M20 2H4c-1.1 0-1.99.9-1.99 2L2 22l4-4h14c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2zM6 9h12v2H6V9zm8 5H6v-2h8v2zm4-6H6V6h12v2z"/></svg>
          <svg viewBox="0 0 24 24" style="width: 18px; height: 18px;"><path d="M3 3h8v8H3zm10 0h8v8h-8zM3 13h8v8H3zm10 0h8v8h-8z"/></svg>
        </div>
      </div>

      <div class="balance-section">
        <div class="balance-label">В кошельке</div>
        <div class="balance-row">
          <div class="balance-amount" id="main-balance-display">0 <span>₽ ›</span></div>
          <div class="balance-actions">
            <svg viewBox="0 0 24 24" style="width: 22px; height: 22px;" onclick="haptic()"><path d="M12 4.5C7 4.5 2.73 7.61 1 12c1.73 4.39 6 7.5 11 7.5s9.27-3.11 11-7.5c-1.73-4.39-6-7.5-11-7.5zM12 17c-2.76 0-5-2.24-5-5s2.24-5 5-5 5 2.24 5 5-2.24 5-5 5zm0-8c-1.66 0-3 1.34-3 3s1.34 3 3 3 3-1.34 3-3-1.34-3-3-3z"/></svg>
            <svg viewBox="0 0 24 24" style="width: 22px; height: 22px;" onclick="haptic()"><path d="M6 10c-1.1 0-2 .9-2 2s.9 2 2 2 2-.9 2-2-.9-2-2-2zm12 0c-1.1 0-2 .9-2 2s.9 2 2 2 2-.9 2-2-.9-2-2-2zm-6 0c-1.1 0-2 .9-2 2s.9 2 2 2 2-.9 2-2-.9-2-2-2z"/></svg>
          </div>
        </div>
      </div>

      <div class="cards-row">
        <div class="card-column">
          <div class="card card-mini" onclick="haptic()"><svg viewBox="0 0 24 24"><path d="M20 4H4c-1.11 0-1.99.89-1.99 2L2 18c0 1.11.89 2 2 2h16c1.11 0 2-.89 2-2V6c0-1.11-.89-2-2-2zm0 14H4v-6h16v6zm0-10H4V6h16v2z"/></svg></div>
          <div class="card card-mini" onclick="haptic()"><svg viewBox="0 0 24 24"><path d="M12 1L3 5v6c0 5.55 3.84 10.74 9 12 5.16-1.26 9-6.45 9-12V5l-9-4zm0 10.99h7c-.53 4.12-3.28 7.79-7 8.94V12H5V6.3l7-3.11v8.8z"/></svg></div>
        </div>
        
        <div class="card" onclick="openCard3D()">
          <div class="card-chip"></div>
          <div><div class="card-balance">0,00 ₽</div><div class="card-label">Счет •• 3566</div></div>
        </div>
        
        <div class="card green" onclick="haptic()">
          <svg viewBox="0 0 24 24" style="width: 24px; height: 24px; background: #fff; border-radius: 50%; color: var(--sber-green); z-index: 2; padding: 2px;"><path d="M14.5 18.5c-3.5 0-6-2.5-6-6s2.5-6 6-6 4.5 2 4.5 2l-2 2s-1-1.5-2.5-1.5-3 1.5-3 3.5 1.5 3.5 3 3.5 2.5-1.5 2.5-1.5l2 2s-1 2-4.5 2z"/></svg>
          <div style="z-index: 2;"><div class="card-balance">0</div><div class="card-label">Бонусы</div></div>
        </div>
      </div>

      <div class="action-buttons-row">
        <button class="main-action-btn primary" onclick="openTopUpModal()">
          <svg viewBox="0 0 24 24"><path d="M19 13h-6v6h-2v-6H5v-2h6V5h2v6h6v2z"/></svg>
          Пополнить
        </button>
        <button class="main-action-btn" onclick="openWithdrawMainModal()">
          <svg viewBox="0 0 24 24"><path d="M19 13H5v-2h14v2z"/></svg>
          Вывести
        </button>
      </div>

      <div class="section-header-row">
        <div class="section-title">История <svg viewBox="0 0 24 24" style="width: 18px; height: 18px;"><path d="M7.41 8.59L12 13.17l4.59-4.58L18 10l-6 6-6-6 1.41-1.41z"/></svg></div>
        <button class="btn-more" onclick="switchTab('payments', document.getElementById('nav-payments'))">Ещё ›</button>
      </div>

      <div class="transfer-block">
        <div class="transfer-input" onclick="openTransferModal()"><span>Перевести по юзернейму</span><button class="transfer-btn"><svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg></button></div>
        <div class="transfer-actions">
          <button class="action-btn" onclick="openTransferModal()"><svg viewBox="0 0 24 24"><path d="M16 17.01V10h-2v7.01h-3L15 21l4-3.99h-3zM9 3L5 6.99h3V14h2V6.99h3L9 3z"/></svg><span class="text">Между<br>своими</span></button>
          <button class="action-btn" onclick="openTransferModal()"><svg viewBox="0 0 24 24"><path d="M11.99 2C6.47 2 2 6.48 2 12s4.47 10 9.99 10C17.52 22 22 17.52 22 12S17.52 2 11.99 2zm6.93 6h-2.95c-.32-1.25-.78-2.45-1.38-3.56 1.84.63 3.37 1.91 4.33 3.56zM12 4.04c.83 1.2 1.48 2.53 1.91 3.96h-3.82c.43-1.43 1.08-2.76 1.91-3.96zM4.26 14C4.1 13.36 4 12.69 4 12s.1-1.36.26-2h3.38c-.08.66-.14 1.32-.14 2 0 .68.06 1.34.14 2H4.26zm.82 2h2.95c.32 1.25.78 2.45 1.38 3.56-1.84-.63-3.37-1.9-4.33-3.56zm2.95-8H5.08c.96-1.66 2.49-2.93 4.33-3.56C8.81 5.55 8.35 6.75 8.03 8zM12 19.96c-.83-1.2-1.48-2.53-1.91-3.96h3.82c-.43 1.43-1.08 2.76-1.91 3.96zM14.34 14H9.66c-.09-.66-.16-1.32-.16-2 0-.68.07-1.35.16-2h4.68c.09.65.16 1.32.16 2 0 .68-.07 1.34-.16 2zm.25 5.56c.6-1.11 1.06-2.31 1.38-3.56h2.95c-.96 1.65-2.49 2.93-4.33 3.56zM16.36 14c.08-.66.14-1.32.14-2 0-.68-.06-1.34-.14-2h3.38c.16.64.26 1.31.26 2s-.1 1.36-.26 2h-3.38z"/></svg><span class="text">В другую<br>страну</span></button>
        </div>
      </div>
    </div>

    <!-- ЭКРАН 2: НАКОПЛЕНИЯ -->
    <div id="screen-savings" class="screen">
      <div class="section-header-row" style="margin-top: 10px;"><div class="section-title">Мои копилки</div></div>
      <div id="piggy-list"></div>
      <button class="btn-create" onclick="openCreateModal()">+ Создать копилку</button>
    </div>

    <!-- ЭКРАН 3: ДЛЯ ЖИЗНИ -->
    <div id="screen-life" class="screen">
      <div class="section-header-row" style="margin-top: 10px;"><div class="section-title">Сберегательный счет</div></div>
      <div class="deposit-card">
        <div class="deposit-title">Вклад «Для жизни»</div>
        <div class="deposit-rate">3%</div>
        <div style="font-size: 13px; color: var(--text-muted); z-index: 1;">Годовая ставка</div>
        <div style="margin-top: 15px; z-index: 1;">
          <div style="font-size: 12px; color: var(--text-muted); margin-bottom: 4px;">Ваш баланс:</div>
          <div class="deposit-balance" id="deposit-balance-display">0 ₽</div>
        </div>
        <div class="deposit-actions">
          <button class="deposit-btn primary" onclick="openDepositLifeModal()">Положить</button>
          <button class="deposit-btn" onclick="openWithdrawLifeModal()">Вывести</button>
        </div>
      </div>
      <div style="margin: 0 20px; padding: 15px; background: rgba(255,255,255,0.03); border-radius: 12px; font-size: 12px; color: var(--text-muted); line-height: 1.5;">
        Проценты начисляются ежедневно. Вы можете снять деньги в любой момент без потери накопленного дохода.
      </div>
    </div>

    <!-- ЭКРАН 4: ПЛАТЕЖИ -->
    <div id="screen-payments" class="screen">
      <div class="section-header-row" style="margin-top: 10px;"><div class="section-title">История операций</div></div>
      <div id="payments-history-list"></div>
    </div>
  </div>

  <!-- МОДАЛЬНОЕ ОКНО: 3D КАРТА -->
  <div class="modal-overlay" id="modal-card-3d" onclick="closeModals(event)">
    <div class="card-3d-wrapper" id="card-3d-wrapper">
      <div class="card-3d-face card-3d-front">
        <div style="display: flex; justify-content: space-between; align-items: flex-start;"><div class="card-3d-logo">СберБанк</div><div class="card-3d-chip"></div></div>
        <div><div class="card-3d-num">2202 20•• •••• 3566</div><div style="margin-top: 15px; display: flex; justify-content: space-between;"><div class="card-3d-name">KOMARU USER</div><div style="font-size: 14px;">12/28</div></div></div>
      </div>
      <div class="card-3d-face card-3d-back">
        <div class="magnetic-stripe"></div><div class="cvv-panel"><span>***</span></div>
        <div class="back-footer"><div>ООО "СберБанк"</div><div>sberbank.ru</div></div>
        <div style="margin-top: auto; padding: 20px; text-align: center; color: rgba(255,255,255,0.3); font-size: 10px; line-height: 1.4;">Настоящая карта является собственностью СберБанка. Использование карты регулируется условиями договора.</div>
      </div>
    </div>
    <div class="hint-text">Потяни карту для вращения</div>
  </div>

  <!-- МОДАЛЬНЫЕ ОКНА ДЛЯ КОПИЛОК -->
  <div class="modal-overlay" id="modal-create">
    <div class="modal-content">
      <div class="modal-title">Новая копилка</div>
      <div class="input-group"><label>Название копилки</label><input type="text" class="input-field" id="input-piggy-name" placeholder="Например: Отпуск"></div>
      <button class="modal-btn" onclick="createPiggy()">Создать</button><button class="modal-btn cancel" onclick="closeModals()">Отмена</button>
    </div>
  </div>

  <div class="modal-overlay" id="modal-deposit">
    <div class="modal-content">
      <div class="modal-title">Пополнить копилку</div>
      <div class="input-group"><label>Сумма (₽)</label><input type="number" class="input-field" id="input-deposit-amount" placeholder="0"></div>
      <button class="modal-btn" onclick="depositToPiggy()">Пополнить</button><button class="modal-btn cancel" onclick="closeModals()">Отмена</button>
    </div>
  </div>

  <div class="modal-overlay" id="modal-withdraw">
    <div class="modal-content">
      <div class="modal-title">Перевести на счет</div>
      <div class="input-group"><label>Сумма (₽)</label><input type="number" class="input-field" id="input-withdraw-amount" placeholder="0"></div>
      <button class="modal-btn" onclick="withdrawFromPiggy()">Перевести</button><button class="modal-btn cancel" onclick="closeModals()">Отмена</button>
    </div>
  </div>

  <div class="modal-overlay" id="modal-piggy-menu">
    <div class="modal-content">
      <div class="modal-title" id="piggy-menu-title">Копилка</div>
      <div style="text-align: center; margin-bottom: 20px;"><div style="font-size: 36px; font-weight: 800; color: var(--sber-green);" id="piggy-menu-balance">0 ₽</div><div style="font-size: 14px; color: var(--text-muted);">Текущий баланс</div></div>
      <button class="modal-btn" onclick="openDepositModal()">Пополнить</button><button class="modal-btn" onclick="openWithdrawModal()">Перевести на счет</button><button class="modal-btn cancel" onclick="closeModals()">Закрыть</button>
    </div>
  </div>

  <!-- МОДАЛЬНЫЕ ОКНА ДЛЯ ВКЛАДА -->
  <div class="modal-overlay" id="modal-life-deposit">
    <div class="modal-content">
      <div class="modal-title">Положить на вклад</div>
      <div class="input-group"><label>Сумма (₽)</label><input type="number" class="input-field" id="input-life-deposit-amount" placeholder="0"></div>
      <button class="modal-btn" onclick="depositToLife()">Положить под 3%</button><button class="modal-btn cancel" onclick="closeModals()">Отмена</button>
    </div>
  </div>

  <div class="modal-overlay" id="modal-life-withdraw">
    <div class="modal-content">
      <div class="modal-title">Вывести со вклада</div>
      <div class="input-group"><label>Сумма (₽)</label><input type="number" class="input-field" id="input-life-withdraw-amount" placeholder="0"></div>
      <button class="modal-btn" onclick="withdrawFromLife()">Вывести на счет</button><button class="modal-btn cancel" onclick="closeModals()">Отмена</button>
    </div>
  </div>

  <!-- МОДАЛЬНЫЕ ОКНА ДЛЯ ГЛАВНОГО СЧЕТА -->
  <div class="modal-overlay" id="modal-main-topup">
    <div class="modal-content">
      <div class="modal-title">Пополнение счета</div>
      <p style="text-align: center; color: var(--text-muted); font-size: 13px; margin-bottom: 15px;">Курс: 1 ⭐ = 100 ₽</p>
      <div class="input-group"><label>Сумма (₽)</label><input type="number" class="input-field" id="input-main-topup-amount" placeholder="0"></div>
      <button class="modal-btn" onclick="topUpMain()">Оплатить Статиками</button><button class="modal-btn cancel" onclick="closeModals()">Отмена</button>
    </div>
  </div>

  <div class="modal-overlay" id="modal-main-withdraw">
    <div class="modal-content">
      <div class="modal-title">Вывод средств</div>
      <p style="text-align: center; color: var(--text-muted); font-size: 13px; margin-bottom: 15px;">Курс: 1000 ₽ = 1 ⭐</p>
      <div class="input-group"><label>Сумма (₽)</label><input type="number" class="input-field" id="input-main-withdraw-amount" placeholder="0"></div>
      <button class="modal-btn" onclick="withdrawMain()">Вывести в Статики</button><button class="modal-btn cancel" onclick="closeModals()">Отмена</button>
    </div>
  </div>

  <!-- НОВОЕ ОКНО ПЕРЕВОДА -->
  <div class="modal-overlay" id="modal-transfer">
    <div class="modal-content">
      <div class="modal-title">Перевод по юзернейму</div>
      <div class="input-group"><label>Юзернейм получателя (без @)</label><input type="text" class="input-field" id="input-transfer-username" placeholder="username"></div>
      <div class="input-group"><label>Сумма (₽)</label><input type="number" class="input-field" id="input-transfer-amount" placeholder="0"></div>
      <button class="modal-btn" onclick="transferMoney()">Перевести</button><button class="modal-btn cancel" onclick="closeModals()">Отмена</button>
    </div>
  </div>

  <!-- НИЖНЕЕ МЕНЮ -->
  <div class="bottom-nav">
    <div class="nav-item active" id="nav-main" onclick="switchTab('main', this)"><svg viewBox="0 0 24 24"><path d="M10 20v-6h4v6h5v-8h3L12 3 2 12h3v8z"/></svg><span>Главный</span></div>
    <div class="nav-item" id="nav-savings" onclick="switchTab('savings', this)"><svg viewBox="0 0 24 24"><path d="M5 9.2h3V19H5zM10.6 5h2.8v14h-2.8zm5.6 8H19v6h-2.8z"/></svg><span>Накопления</span></div>
    <div class="nav-item" id="nav-life" onclick="switchTab('life', this)"><svg viewBox="0 0 24 24"><path d="M12 12c2.21 0 4-1.79 4-4s-1.79-4-4-4-4 1.79-4 4 1.79 4 4 4zm0 2c-2.67 0-8 1.34-8 4v2h16v-2c0-2.66-5.33-4-8-4z"/></svg><span>Для жизни</span></div>
    <div class="nav-item" id="nav-payments" onclick="switchTab('payments', this)"><svg viewBox="0 0 24 24"><path d="M16 17.01V10h-2v7.01h-3L15 21l4-3.99h-3zM9 3L5 6.99h3V14h2V6.99h3L9 3z"/></svg><span>Платежи</span></div>
  </div>

<script>
  const tg = window.Telegram?.WebApp || { HapticFeedback: { impactOccurred: () => {} }, ready: () => {}, expand: () => {} };
  tg.ready(); tg.expand();
  if (tg.setHeaderColor) tg.setHeaderColor('#0A0A0A'); 

  function haptic() { if(tg.HapticFeedback) tg.HapticFeedback.impactOccurred('light'); }
  const userId = tg?.initDataUnsafe?.user?.id || 123456789;

  function switchTab(tabName, el) {
    haptic();
    document.querySelectorAll('.screen').forEach(s => s.classList.remove('active'));
    document.getElementById(`screen-${tabName}`).classList.add('active');
    document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
    if(el) el.classList.add('active');
    const titles = { main: 'СберБанк', savings: 'Накопления', life: 'Для жизни', payments: 'Платежи' };
    document.getElementById('header-title').innerText = titles[tabName] || 'СберБанк';
  }

  let mainBalance = 0, lifeDepositBalance = 0, lifeDepositIncome = 0, piggies = [], currentPiggyIndex = -1, paymentsHistory = [];

  function updateUI() {
    document.getElementById('main-balance-display').innerHTML = `${mainBalance.toFixed(2)} <span>₽ ›</span>`;
    document.getElementById('deposit-balance-display').innerText = `${(lifeDepositBalance + lifeDepositIncome).toFixed(2)} ₽`;
    renderPiggies();
    renderPaymentsHistory();
  }

  function renderPaymentsHistory() {
    const list = document.getElementById('payments-history-list');
    list.innerHTML = paymentsHistory.length === 0 ? `<div style="text-align: center; color: var(--text-muted); margin-top: 20px;">Операций пока нет</div>` : '';
    paymentsHistory.forEach(tx => {
      const isPositive = tx.amount > 0;
      const amountStr = (isPositive ? '+' : '') + tx.amount.toFixed(2) + ' ₽';
      const div = document.createElement('div');
      div.className = 'history-item';
      div.innerHTML = `<div class="history-icon">${isPositive ? '<svg viewBox="0 0 24 24" style="width:20px;height:20px;color:var(--sber-green);"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm5 11h-4v4h-2v-4H7v-2h4V7h2v4h4v2z"/></svg>' : '<svg viewBox="0 0 24 24" style="width:20px;height:20px;color:#FF3B30;"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm5 11H7v-2h10v2z"/></svg>'}</div><div class="history-details"><div class="history-title">${tx.title}</div><div class="history-subtitle">${tx.subtitle}</div></div><div class="history-amount ${isPositive ? 'positive' : 'negative'}">${amountStr}</div>`;
      list.appendChild(div);
    });
  }

  function addTransaction(title, subtitle, amount) { paymentsHistory.unshift({ title, subtitle, amount }); updateUI(); }

  // ─── ПЕРЕВОД ───
  function openTransferModal() {
    haptic();
    document.getElementById('input-transfer-username').value = '';
    document.getElementById('input-transfer-amount').value = '';
    document.getElementById('modal-transfer').classList.add('active');
  }

  function transferMoney() {
    haptic();
    const targetUser = document.getElementById('input-transfer-username').value.trim().replace('@', '');
    const amount = parseFloat(document.getElementById('input-transfer-amount').value);
    
    if (!targetUser) return alert("Введите юзернейм получателя");
    if (isNaN(amount) || amount <= 0) return alert("Введите корректную сумму");
    if (amount > mainBalance) return alert("Недостаточно средств на счете");

    mainBalance -= amount;
    addTransaction("Перевод средств", `Получатель: @${targetUser}`, -amount);
    closeModals();
    alert(`Успешно переведено ${amount} ₽ пользователю @${targetUser}`);
  }

  // ─── ПОПОЛНЕНИЕ / ВЫВОД ───
  function openTopUpModal() { haptic(); document.getElementById('input-main-topup-amount').value = ''; document.getElementById('modal-main-topup').classList.add('active'); }
  function openWithdrawMainModal() { haptic(); document.getElementById('input-main-withdraw-amount').value = ''; document.getElementById('modal-main-withdraw').classList.add('active'); }

  function topUpMain() {
    haptic();
    const amount = parseFloat(document.getElementById('input-main-topup-amount').value);
    if (isNaN(amount) || amount < 100) return alert("Минимум 100 рублей (1 звезда)");

    // Имитация успешной оплаты для теста (в реальности здесь должен быть tg.openInvoice)
    if (tg.openInvoice) {
      tg.openInvoice("https://t.me/$test_invoice_slug", (status) => {
        if (status === 'paid') {
          mainBalance += amount;
          addTransaction("Пополнение через Статики", "Ввод средств", amount);
          closeModals();
        }
      });
    } else {
      alert("Ссылка на оплату: https://t.me/$test_invoice_slug");
    }
  }

  async function withdrawMain() {
    haptic();
    const amount = parseFloat(document.getElementById('input-main-withdraw-amount').value);
    if (isNaN(amount) || amount < 1000) return alert("Минимум 1000 рублей (1 звезда)");
    if (amount > mainBalance) return alert("Недостаточно средств");

    try {
      const res = await fetch('/api/withdraw', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ user_id: userId, amount: amount })
      });
      const data = await res.json();
      if (data.status === 'ok') {
        mainBalance -= amount;
        addTransaction("Вывод в Статики", `Списание ${data.stars_withdrawn} ⭐`, -amount);
        closeModals();
      } else { alert("Ошибка: " + data.error); }
    } catch(e) { alert("Ошибка сети"); }
  }

  // ─── КОПИЛКИ ───
  function renderPiggies() {
    const list = document.getElementById('piggy-list');
    list.innerHTML = piggies.length === 0 ? `<div style="text-align: center; color: var(--text-muted); margin-top: 20px;">У вас пока нет копилок</div>` : '';
    piggies.forEach((p, index) => {
      const div = document.createElement('div');
      div.className = 'piggy-card'; div.onclick = () => openPiggyMenu(index);
      div.innerHTML = `<div class="piggy-icon"><svg viewBox="0 0 24 24" style="width: 24px; height: 24px;"><path d="M11.8 10.9c-2.27-.59-3-1.2-3-2.15 0-1.09 1.01-1.85 2.7-1.85 1.78 0 2.44.85 2.5 2.1h2.21c-.07-1.72-1.12-3.3-3.21-3.81V3h-3v2.16c-1.94.42-3.5 1.68-3.5 3.61 0 2.31 1.91 3.46 4.7 4.13 2.5.6 3 1.48 3 2.41 0 .69-.49 1.79-2.7 1.79-2.06 0-2.87-.92-2.98-2.1h-2.2c.12 2.19 1.76 3.42 3.68 3.83V21h3v-2.15c1.95-.37 3.5-1.5 3.5-3.55 0-2.84-2.43-3.81-4.7-4.4z"/></svg></div><div class="piggy-info"><div class="piggy-name">${p.name}</div><div class="piggy-amount">${p.amount.toFixed(2)} ₽</div></div><svg viewBox="0 0 24 24" style="width: 20px; height: 20px; color: var(--text-muted);"><path d="M8.59 16.59L13.17 12 8.59 7.41 10 6l6 6-6 6-1.41-1.41z"/></svg>`;
      list.appendChild(div);
    });
  }

  function createPiggy() { haptic(); const name = document.getElementById('input-piggy-name').value.trim(); if (!name) return alert("Введите название"); piggies.push({ name: name, amount: 0 }); closeModals(); updateUI(); }
  function openPiggyMenu(index) { haptic(); currentPiggyIndex = index; const p = piggies[index]; document.getElementById('piggy-menu-title').innerText = p.name; document.getElementById('piggy-menu-balance').innerText = `${p.amount.toFixed(2)} ₽`; document.getElementById('modal-piggy-menu').classList.add('active'); }
  function openCreateModal() { haptic(); document.getElementById('input-piggy-name').value = ''; document.getElementById('modal-create').classList.add('active'); }
  function openDepositModal() { haptic(); closeModals(); document.getElementById('input-deposit-amount').value = ''; document.getElementById('modal-deposit').classList.add('active'); }
  function openWithdrawModal() { haptic(); closeModals(); document.getElementById('input-withdraw-amount').value = ''; document.getElementById('modal-withdraw').classList.add('active'); }

  function depositToPiggy() {
    haptic(); const amount = parseFloat(document.getElementById('input-deposit-amount').value);
    if (isNaN(amount) || amount <= 0) return alert("Введите корректную сумму");
    if (amount > mainBalance) return alert("Недостаточно средств");
    mainBalance -= amount; piggies[currentPiggyIndex].amount += amount;
    addTransaction(`Перевод в копилку`, `Копилка «${piggies[currentPiggyIndex].name}»`, -amount);
    closeModals();
  }

  function withdrawFromPiggy() {
    haptic(); const amount = parseFloat(document.getElementById('input-withdraw-amount').value);
    if (isNaN(amount) || amount <= 0) return alert("Введите корректную сумму");
    if (amount > piggies[currentPiggyIndex].amount) return alert("Недостаточно средств в копилке");
    piggies[currentPiggyIndex].amount -= amount; mainBalance += amount;
    addTransaction(`Перевод из копилки`, `Копилка «${piggies[currentPiggyIndex].name}»`, amount);
    closeModals();
  }

  // ─── ВКЛАД ───
  function openDepositLifeModal() { haptic(); closeModals(); document.getElementById('input-life-deposit-amount').value = ''; document.getElementById('modal-life-deposit').classList.add('active'); }
  function openWithdrawLifeModal() { haptic(); closeModals(); document.getElementById('input-life-withdraw-amount').value = ''; document.getElementById('modal-life-withdraw').classList.add('active'); }

  function depositToLife() {
    haptic(); const amount = parseFloat(document.getElementById('input-life-deposit-amount').value);
    if (isNaN(amount) || amount <= 0) return alert("Введите корректную сумму");
    if (amount > mainBalance) return alert("Недостаточно средств на основном счете");
    mainBalance -= amount; lifeDepositBalance += amount;
    const income = amount * 0.03; lifeDepositIncome += income;
    addTransaction(`Пополнение вклада`, `Вклад «Для жизни»`, -amount);
    addTransaction(`Начисление процентов`, `Вклад «Для жизни» (3%)`, income);
    closeModals(); updateUI();
  }

  function withdrawFromLife() {
    haptic(); const amount = parseFloat(document.getElementById('input-life-withdraw-amount').value);
    if (isNaN(amount) || amount <= 0) return alert("Введите корректную сумму");
    const totalAvailable = lifeDepositBalance + lifeDepositIncome;
    if (amount > totalAvailable) return alert("Недостаточно средств на вкладе");
    if (amount <= lifeDepositIncome) { lifeDepositIncome -= amount; } 
    else { const diff = amount - lifeDepositIncome; lifeDepositIncome = 0; lifeDepositBalance -= diff; }
    mainBalance += amount; addTransaction(`Вывод со вклада`, `Вклад «Для жизни»`, amount);
    closeModals(); updateUI();
  }

  // ─── МОДАЛКИ И 3D КАРТА ───
  function closeModals(e) {
    if (e && e.target !== e.currentTarget && e.target.id !== 'modal-card-3d') return;
    haptic(); document.querySelectorAll('.modal-overlay').forEach(m => m.classList.remove('active'));
    if(document.getElementById('card-3d-wrapper')) document.getElementById('card-3d-wrapper').style.transform = 'rotateX(0deg) rotateY(0deg)';
  }

  let isDragging = false, startX = 0, startY = 0, currentRotX = 0, currentRotY = 0;
  const cardWrapper = document.getElementById('card-3d-wrapper');
  function openCard3D() { haptic(); document.getElementById('modal-card-3d').classList.add('active'); currentRotX = 0; currentRotY = 0; cardWrapper.style.transform = `rotateX(0deg) rotateY(0deg)`; }
  cardWrapper.addEventListener('mousedown', startDrag);
  cardWrapper.addEventListener('touchstart', startDrag, {passive: false});
  window.addEventListener('mousemove', drag);
  window.addEventListener('touchmove', drag, {passive: false});
  window.addEventListener('mouseup', endDrag);
  window.addEventListener('touchend', endDrag);
  function startDrag(e) { isDragging = true; startX = e.touches ? e.touches[0].clientX : e.clientX; startY = e.touches ? e.touches[0].clientY : e.clientY; cardWrapper.style.transition = 'none'; }
  function drag(e) { if (!isDragging) return; e.preventDefault(); const clientX = e.touches ? e.touches[0].clientX : e.clientX; const clientY = e.touches ? e.touches[0].clientY : e.clientY; currentRotY += (clientX - startX) * 0.5; currentRotX -= (clientY - startY) * 0.5; currentRotY = Math.max(-180, Math.min(180, currentRotY)); currentRotX = Math.max(-90, Math.min(90, currentRotX)); cardWrapper.style.transform = `rotateX(${currentRotX}deg) rotateY(${currentRotY}deg)`; startX = clientX; startY = clientY; }
  function endDrag() { if (!isDragging) return; isDragging = false; cardWrapper.style.transition = 'transform 0.4s cubic-bezier(0.2, 0.8, 0.2, 1)'; cardWrapper.style.transform = `rotateX(0deg) rotateY(0deg)`; currentRotX = 0; currentRotY = 0; }

  updateUI();
</script>
</body>
</html>
"""

# ─── БОТ: КОМАНДЫ ───────────────────────────────────────────

@dp.message(CommandStart())
async def start_cmd(message: Message):
    web_app_url = "https://sher-j8q8.onrender.com" 
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💳 Открыть СберБанк", web_app=WebAppInfo(url=web_app_url))],
        [InlineKeyboardButton(text="⭐ Пополнить в чате", callback_data="chat_topup")]
    ])
    
    text = (
        "👋 **Добро пожаловать в СберБанк!**\n\n"
        "💳 **Ваша виртуальная карта:**\n"
        "`2202 20•• •••• 3566`\n"
        "Владелец: **KOMARU USER**\n\n"
        "💰 **Текущий баланс:** 0.00 ₽\n\n"
        "Нажмите на кнопку ниже, чтобы открыть приложение или пополнить баланс прямо в чате."
    )
    
    await message.answer(text, reply_markup=kb, parse_mode="Markdown")

@dp.callback_query(F.data == "chat_topup")
async def chat_topup(call: Message):
    stars = 5 
    await bot.send_invoice(
        chat_id=call.from_user.id,
        title="Пополнение баланса",
        description=f"Покупка {stars} ⭐ (500 ₽)",
        payload=f"topup_{call.from_user.id}_{stars}",
        currency="XTR",
        prices=[LabeledPrice(label="Пополнение", amount=stars)],
        provider_token="" 
    )
    await call.answer()

@dp.pre_checkout_query()
async def pre_checkout(query: PreCheckoutQuery):
    await query.answer(ok=True)

@dp.message(F.successful_payment)
async def on_paid(message: Message):
    payload = message.successful_payment.invoice_payload
    await message.answer(f"✅ Оплата прошла успешно!\n\nВаш баланс пополнен.\nID: `{payload}`", parse_mode="Markdown")

# ─── ЭНДПОИНТЫ API ─────────────────────────────────────────

@app.route('/')
def index():
    return render_template_string(HTML_CODE)

@app.route('/api/create_invoice', methods=['POST'])
async def create_invoice():
    data = request.json
    user_id = data.get('user_id')
    amount_rub = float(data.get('amount', 0))
    
    stars = int(amount_rub / RUB_PER_STAR_DEPOSIT)
    if stars < 1:
        return jsonify({"error": "Сумма слишком мала"}), 400

    payload = {
        "title": f"Пополнение на {amount_rub} ₽",
        "description": f"Покупка {stars} ⭐",
        "payload": f"topup_{user_id}_{stars}",
        "currency": "XTR",
        "prices": [{"label": "Пополнение", "amount": stars}]
    }

    async with aiohttp.ClientSession() as session:
        async with session.post(f"{API_URL}/createInvoiceLink", json=payload) as resp:
            result = await resp.json()
            if result.get("ok"):
                return jsonify({"status": "ok", "invoice_link": result["result"]})
            else:
                return jsonify({"error": result.get("description", "Ошибка API")}), 400

@app.route('/api/withdraw', methods=['POST'])
async def withdraw():
    data = request.json
    user_id = data.get('user_id')
    amount_rub = float(data.get('amount', 0))
    
    stars = int(amount_rub / RUB_PER_STAR_WITHDRAW)
    if stars < 1:
        return jsonify({"error": "Сумма слишком мала"}), 400

    payload = {
        "user_id": user_id,
        "star_count": stars,
        "request_id": f"payout_{user_id}_{int(time.time())}"
    }

    async with aiohttp.ClientSession() as session:
        async with session.post(f"{API_URL}/withdrawStarBalance", json=payload) as resp:
            result = await resp.json()
            if result.get("ok"):
                return jsonify({"status": "ok", "stars_withdrawn": stars})
            else:
                return jsonify({"error": result.get("description", "Ошибка API")}), 400

# ─── ЗАПУСК ─────────────────────────────────────────────────
async def process_payments():
    print("Запуск бота...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    threading.Thread(target=lambda: asyncio.run(process_payments()), daemon=True).start()
    
    port = int(os.environ.get("PORT", 5000))
    print(f"Сервер запущен на порту {port}")
    app.run(host="0.0.0.0", port=port, debug=False)