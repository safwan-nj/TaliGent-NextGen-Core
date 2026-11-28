#!/usr/bin/env node
/**
 * TaliGent WhatsApp Bridge
 * جسر WhatsApp Web (Baileys) يتواصل مع بايثون عبر JSON Lines على stdin/stdout.
 *
 * Usage: node bridge.mjs <authDir>
 *
 * stdout events  : {"event": "...", ...}
 *   status   {state: connecting|qr|connected|reconnecting|disconnected}
 *   qr       {qr: <dataURL png>, expires_in}
 *   connected{me: {id, phone, name}}
 *   logged_out
 *   message  {id, chat, sender, sender_pn, from_me, is_group, text, ts, push_name}
 *   sent     {req_id, ok, error?}
 *   error    {message}
 * stdin commands : {"cmd": "logout" | "stop" | "send", ...}
 */
import fs from 'node:fs';
import readline from 'node:readline';
import pino from 'pino';
import QRCode from 'qrcode';
import makeWASocket, {
  useMultiFileAuthState,
  DisconnectReason,
  fetchLatestBaileysVersion,
  Browsers,
  proto,
  downloadMediaMessage,
} from '@whiskeysockets/baileys';

const authDir = process.argv[2];
if (!authDir) {
  process.stderr.write('auth dir argument required\n');
  process.exit(2);
}
fs.mkdirSync(authDir, { recursive: true });

const logger = pino({ level: 'silent' });
const MAX_RECONNECTS = 6;
let sock = null;
let reconnects = 0;
let stopping = false;
let me = null;

function emit(obj) {
  try {
    process.stdout.write(JSON.stringify(obj) + '\n');
  } catch { /* parent gone */ }
}

const digits = (jid) => (jid || '').split('@')[0].split(':')[0].replace(/\D/g, '');

function extractText(message) {
  if (!message) return '';
  const m = message.ephemeralMessage?.message || message.viewOnceMessage?.message || message.documentWithCaptionMessage?.message || message;
  return (
    m.conversation ||
    m.extendedTextMessage?.text ||
    m.imageMessage?.caption ||
    m.videoMessage?.caption ||
    m.documentMessage?.caption ||
    m.documentWithCaptionMessage?.message?.documentMessage?.caption ||
    ''
  );
}

function getMediaInfo(message) {
  if (!message) return null;
  const m = message.ephemeralMessage?.message || message.viewOnceMessage?.message || message.documentWithCaptionMessage?.message || message;
  if (m.imageMessage) {
    return { type: 'image', mime: m.imageMessage.mimetype || 'image/jpeg', caption: m.imageMessage.caption || '' };
  }
  if (m.audioMessage) {
    return {
      type: 'audio',
      mime: m.audioMessage.mimetype || 'audio/ogg',
      is_voice: Boolean(m.audioMessage.ptt)
    };
  }
  if (m.videoMessage) {
    return { type: 'video', mime: m.videoMessage.mimetype || 'video/mp4', caption: m.videoMessage.caption || '' };
  }
  if (m.documentMessage) {
    return {
      type: 'document',
      mime: m.documentMessage.mimetype || 'application/octet-stream',
      filename: m.documentMessage.fileName || 'file',
      caption: m.documentMessage.caption || ''
    };
  }
  if (m.documentWithCaptionMessage?.message?.documentMessage) {
    const doc = m.documentWithCaptionMessage.message.documentMessage;
    return {
      type: 'document',
      mime: doc.mimetype || 'application/octet-stream',
      filename: doc.fileName || 'file',
      caption: doc.caption || ''
    };
  }
  if (m.stickerMessage) {
    return { type: 'sticker', mime: m.stickerMessage.mimetype || 'image/webp' };
  }
  return null;
}

async function start() {
  emit({ event: 'status', state: reconnects ? 'reconnecting' : 'connecting' });
  const { state, saveCreds } = await useMultiFileAuthState(authDir);
  let version;
  try {
    ({ version } = await fetchLatestBaileysVersion());
  } catch { /* use bundled default */ }

  sock = makeWASocket({
    ...(version ? { version } : {}),
    auth: state,
    logger,
    printQRInTerminal: false,
    browser: Browsers.windows('TaliGent'),
    markOnlineOnConnect: false,
    syncFullHistory: false,
  });

  sock.ev.on('creds.update', saveCreds);

  sock.ev.on('connection.update', async (u) => {
    const { connection, lastDisconnect, qr } = u;
    if (qr) {
      try {
        const dataUrl = await QRCode.toDataURL(qr, { margin: 1, width: 280 });
        emit({ event: 'qr', qr: dataUrl, expires_in: 20 });
        emit({ event: 'status', state: 'qr' });
      } catch (e) {
        emit({ event: 'error', message: 'QR render failed: ' + e.message });
      }
    }
    if (connection === 'open') {
      reconnects = 0;
      const id = sock.user?.id || '';
      me = { id, phone: digits(id), name: sock.user?.name || sock.user?.verifiedName || '' };
      emit({ event: 'connected', me });
      emit({ event: 'status', state: 'connected' });
    } else if (connection === 'close') {
      const code = lastDisconnect?.error?.output?.statusCode;
      if (code === DisconnectReason.loggedOut) {
        try { fs.rmSync(authDir, { recursive: true, force: true }); } catch {}
        emit({ event: 'logged_out' });
        emit({ event: 'status', state: 'disconnected' });
        process.exit(0);
      }
      if (stopping) {
        emit({ event: 'status', state: 'disconnected' });
        process.exit(0);
      }
      // restartRequired (515) is expected right after pairing -> reconnect immediately
      if (code === DisconnectReason.restartRequired) {
        return start().catch(fatal);
      }
      reconnects += 1;
      if (reconnects > MAX_RECONNECTS) {
        emit({ event: 'error', message: `Connection closed (code ${code}); max reconnect attempts reached` });
        emit({ event: 'status', state: 'disconnected' });
        process.exit(1);
      }
      const delay = Math.min(30000, 1000 * 2 ** reconnects);
      emit({ event: 'status', state: 'reconnecting', attempt: reconnects, delay_ms: delay, code });
      setTimeout(() => start().catch(fatal), delay);
    }
  });

  sock.ev.on('messages.upsert', async ({ messages, type }) => {
    if (type !== 'notify') return;
    for (const msg of messages) {
      const key = msg.key || {};
      const chat = key.remoteJid || '';
      if (!chat || chat === 'status@broadcast') continue;
      const text = extractText(msg.message);
      const mediaInfo = getMediaInfo(msg.message);
      if (!text && !mediaInfo) continue;

      let mediaPayload = null;
      if (mediaInfo) {
        try {
          const buffer = await downloadMediaMessage(
            msg,
            'buffer',
            {},
            {
              logger,
              reuploadRequest: (update) => sock.updateMediaMessage(update),
            }
          );
          if (buffer && buffer.length > 0) {
            mediaPayload = {
              type: mediaInfo.type,
              mime: mediaInfo.mime,
              is_voice: Boolean(mediaInfo.is_voice),
              filename: mediaInfo.filename || '',
              caption: mediaInfo.caption || '',
              data_base64: buffer.toString('base64'),
              size: buffer.length
            };
          }
        } catch (downloadErr) {
          emit({ event: 'error', message: `Media download failed: ${downloadErr.message}` });
        }
      }

      const isGroup = chat.endsWith('@g.us');
      const sender = isGroup ? (key.participant || '') : chat;
      emit({
        event: 'message',
        id: key.id,
        chat,
        sender,
        sender_pn: key.senderPn || key.participantPn || '',
        from_me: Boolean(key.fromMe),
        is_group: isGroup,
        text: text || mediaInfo?.caption || (mediaInfo?.type === 'audio' ? '[تسجيل صوتي]' : (mediaInfo?.type === 'image' ? '[صورة]' : '[مرفق]')),
        media: mediaPayload,
        ts: Number(msg.messageTimestamp || 0),
        push_name: msg.pushName || '',
      });
    }
  });
}

function fatal(e) {
  emit({ event: 'error', message: String(e?.message || e) });
  emit({ event: 'status', state: 'disconnected' });
  process.exit(1);
}

const rl = readline.createInterface({ input: process.stdin });
rl.on('line', async (line) => {
  let cmd;
  try { cmd = JSON.parse(line); } catch { return; }
  try {
    if (cmd.cmd === 'stop') {
      stopping = true;
      try { sock?.end(undefined); } catch {}
      setTimeout(() => process.exit(0), 500);
    } else if (cmd.cmd === 'logout') {
      stopping = true;
      try { await sock?.logout(); } catch {}
      try { fs.rmSync(authDir, { recursive: true, force: true }); } catch {}
      emit({ event: 'logged_out' });
      emit({ event: 'status', state: 'disconnected' });
      setTimeout(() => process.exit(0), 300);
    } else if (cmd.cmd === 'presence') {
      const type = cmd.type || 'composing'; // 'composing' (typing/writing) or 'paused'
      if (sock && cmd.to) {
        await sock.sendPresenceUpdate(type, cmd.to);
      }
      emit({ event: 'presence_updated', req_id: cmd.req_id, ok: true });
    } else if (cmd.cmd === 'send') {
      const options = {};
      if (cmd.quoted_id) {
        options.quoted = proto.WebMessageInfo.fromObject({
          key: {
            remoteJid: cmd.to,
            id: cmd.quoted_id,
            fromMe: Boolean(cmd.quoted_from_me),
            participant: cmd.quoted_participant || undefined,
          },
          message: {
            conversation: String(cmd.quoted_text || ''),
          },
        });
      }

      // Check if sending audio/voice note, image, or document file
      if (cmd.audio_base64) {
        const audioBuf = Buffer.from(cmd.audio_base64, 'base64');
        const isVoice = Boolean(cmd.is_voice !== false); // default to true (PTT voice note)
        const mime = cmd.mimetype || 'audio/ogg; codecs=opus';
        await sock.sendMessage(cmd.to, { audio: audioBuf, mimetype: mime, ptt: isVoice }, options);
      } else if (cmd.image_base64) {
        const imgBuf = Buffer.from(cmd.image_base64, 'base64');
        const caption = cmd.caption ? String(cmd.caption) : (cmd.text ? String(cmd.text) : '');
        await sock.sendMessage(cmd.to, { image: imgBuf, caption }, options);
      } else if (cmd.document_base64) {
        const docBuf = Buffer.from(cmd.document_base64, 'base64');
        const fileName = cmd.filename || 'file.bin';
        const mimetype = cmd.mimetype || 'application/octet-stream';
        const caption = cmd.caption ? String(cmd.caption) : (cmd.text ? String(cmd.text) : '');
        await sock.sendMessage(cmd.to, { document: docBuf, fileName, mimetype, caption }, options);
      } else {
        await sock.sendMessage(cmd.to, { text: String(cmd.text || '') }, options);
      }
      emit({ event: 'sent', req_id: cmd.req_id, ok: true });
    }
  } catch (e) {
    emit({ event: 'sent', req_id: cmd.req_id, ok: false, error: String(e?.message || e) });
  }
});
// Parent process closed our stdin -> shut down cleanly
rl.on('close', () => {
  stopping = true;
  try { sock?.end(undefined); } catch {}
  setTimeout(() => process.exit(0), 300);
});

start().catch(fatal);

