// ============================================================
// TASK 2: Silent Crash Prevention
// Capture any unhandled error and keep the window open
// ============================================================
process.on('uncaughtException', (err) => {
    console.error('\n====================================================');
    console.error('CRITICAL FATAL ERROR (uncaughtException):', err);
    console.error('====================================================\n');
    console.log('Press ENTER to close this window...');
    process.stdin.resume();
    process.stdin.once('data', () => process.exit(1));
});

process.on('unhandledRejection', (reason, promise) => {
    console.error('\n====================================================');
    console.error('UNHANDLED PROMISE (unhandledRejection):', reason);
    console.error('====================================================\n');
});

try {
    require.resolve('express');
} catch (e) {
    console.error('\n====================================================');
    console.error('FATAL ERROR: Missing Node dependencies (e.g. express).');
    console.error('Please run "npm install" before starting the server.');
    console.error('====================================================\n');
    process.exit(1);
}

// Load the generated .env when dotenv is available (it is declared in
// package.json). Non-fatal: an old build without dotenv, or an unreadable
// .env, must never stop the server from starting.
try {
    require.resolve('dotenv');
    require('dotenv').config();
} catch (e) {
    // Environment-only configuration still works.
}

const express = require('express');
const path = require('path');
const fs = require('fs');
const crypto = require('crypto');
const fsPromises = require('fs').promises;
const { exec } = require('child_process');
const http = require('http');
const { WebSocketServer } = require('ws');
const helmet = require('helmet');
const { SyncRedactor } = require('redact-pii');
const analyticsEngine = require('./analytics-engine');
const dbCrypto = require('./db-crypto');
const auth = require('./server-auth'); // NEW: Import auth engine
const ragEngine = require('./rag_engine'); // NEW: Vector RAG Engine


// --- INITIAL CONFIGURATION ---
const app = express();
app.use(helmet({
  contentSecurityPolicy: {
    directives: {
      ...helmet.contentSecurityPolicy.getDefaultDirectives(),
      "script-src": ["'self'"],
      "style-src": ["'self'", "'unsafe-inline'", "https://fonts.googleapis.com"],
      "img-src": ["'self'", "data:", "https:"],
      "connect-src": ["'self'", "ws:", "wss:", "http:", "https:"]
    },
  },
}));
// Same-origin application: no wildcard CORS. A permissive CORS policy here
// would let any web page reach the unauthenticated localhost APIs.
const server = http.createServer(app);
const wss = new WebSocketServer({
  server,
  // Reject cross-origin WebSocket upgrades: a browser page from another origin
  // must not be able to attach to this local server. Requests without an
  // Origin header (non-browser clients) are allowed.
  verifyClient: (info, done) => {
    const headers = info.req.headers || {};
    const origin = info.origin || headers.origin;
    if (!origin) return done(true);
    let originHost;
    try {
      originHost = new URL(origin).host;
    } catch (e) {
      return done(false, 403, 'Forbidden');
    }
    if (!headers.host || originHost !== headers.host) {
      return done(false, 403, 'Forbidden');
    }
    done(true);
  }
});

let shutdownTimer = null; // Centralized shutdown handler
const SHUTDOWN_TIMEOUT = 45000; // 45 seconds (increased to support slow navigation)
const STARTUP_GRACE_PERIOD = 600000; // 10 minutes for first startup

function resetShutdownTimer() {
    if (shutdownTimer) {
        clearTimeout(shutdownTimer);
        shutdownTimer = null;
    }
}

function startShutdownTimer(delay = SHUTDOWN_TIMEOUT) {
    resetShutdownTimer();
    shutdownTimer = setTimeout(() => {
        if (wss.clients.size === 0) {
            console.log(`[SHUTDOWN] No clients connected for ${delay/1000}s. Shutting down...`);
            shutdown();
        }
    }, delay);
}

const redactor = new SyncRedactor({
  builtInRedactors: {
    digits: { enabled: false }
  }
});


let port = Number(process.env.PORT) || 3000;

// TASK 1: File Mutabili → Percorso persistente esterno per file pacchettizzati
const isPkg = typeof process.pkg !== 'undefined';
const baseDir = isPkg ? path.dirname(process.execPath) : process.cwd();
const dbPath = path.join(baseDir, 'database.json');
const authPath = path.join(baseDir, 'auth.json');
const lockPath = path.join(baseDir, '.metaopencoach.lock');
// First-run marker: certifies that database.json is still the untouched
// bootstrap database created by initDb. Without it an existing database is
// treated as real data that registration must never overwrite.
const firstRunMarkerPath = path.join(baseDir, '.metaopencoach.firstrun');

// Set at startup when accounts exist but database.json cannot possibly hold
// their data (missing, plaintext or invalid). readDb then fails every API call
// with this operational message instead of falling back to default data.
let startupDbError = null;

let startupTimeout = null;

// --- DATABASE MANAGEMENT (JSON FILE) ASYNC ---
// FIX: Serialized write queue to prevent race conditions on database.json.
// All writes are queued and never executed in parallel.
let dbWriteQueue = Promise.resolve();

// --- PREDEFINED AI CONFIGURATION (Injected by gaGemini.py) ---
const AI_PROVIDER_DEFAULT = 'lmstudio';
const AI_BASE_URL_DEFAULT = 'http://localhost:1234/v1';
const AI_MODEL_DEFAULT = 'qwen3.5-2b';
const PERSONALIZED_CONTEXT_BASE = `__PERSONALIZED_CONTEXT_PLACEHOLDER__`;
const VARIABLES_TO_EXTRACT = `__VARIABLES_TO_EXTRACT_PLACEHOLDER__`;
const PROFILE_QUESTIONS_BASE = `__PROFILE_QUESTIONS_PLACEHOLDER__`;

function defaultDb() {
    return {
        settings: {
            apiKey: '',
            aiProvider: process.env.AI_PROVIDER || AI_PROVIDER_DEFAULT,
            aiBaseUrl: process.env.AI_BASE_URL || AI_BASE_URL_DEFAULT,
            aiModel: process.env.AI_MODEL || AI_MODEL_DEFAULT,
            configDone: false
        },
        users: [],
        analytics: { lastCalculation: null, globalMetrics: {}, patterns: {}, benchmarks: {} }
    };
}

// Strict reader: a database that exists but cannot be read/decrypted/parsed is
// an error, never an empty database. Defaults are returned only when the file
// does not exist at all (true first run).
async function readDb(dek) {
    // Crash, do not limp: a known-bad database is an explicit failure, never a
    // silent empty database that the UI would treat as "no clients yet".
    if (startupDbError) throw new HttpError(500, startupDbError, true);

    await dbWriteQueue; // Reader lock: wait for pending writes
    let rawData;
    try {
        rawData = await fsPromises.readFile(dbPath, 'utf8');
    } catch (error) {
        if (error.code === 'ENOENT') return defaultDb();
        throw new Error(`Database read failed: ${error.message}`);
    }

    if (!dek) throw new HttpError(500, 'Database decryption key is missing for this request.', true);

    let decrypted;
    try {
        decrypted = dbCrypto.decrypt(rawData, dek);
    } catch (error) {
        throw new HttpError(
            500,
            `database.json cannot be decrypted with the current account key (${error.message}). ` +
            'The file was left untouched: restore it from a backup before using the app.',
            true
        );
    }
    let parsed;
    try {
        parsed = JSON.parse(decrypted);
    } catch (error) {
        throw new HttpError(500, `Database content is not valid JSON: ${error.message}`, true);
    }
    return { ...defaultDb(), ...parsed };
}

// --- FIRST-RUN MARKER ------------------------------------------------------
// The bootstrap database written by initDb holds default data only and is
// encrypted with a throwaway key that is not persisted. The marker records the
// sha256 of that ciphertext (and, while registering, of the next ciphertext
// too). A first-run registration may only replace a database whose hash is
// listed: anything else is real data and must never be overwritten.
function sha256Hex(value) {
    return crypto.createHash('sha256').update(value, 'utf8').digest('hex');
}

function readFirstRunMarkerHashes() {
    try {
        const parsed = JSON.parse(fs.readFileSync(firstRunMarkerPath, 'utf8'));
        if (!parsed || !Array.isArray(parsed.hashes)) return null;
        return parsed.hashes.filter(hash => typeof hash === 'string' && /^[0-9a-f]{64}$/.test(hash));
    } catch (error) {
        return null; // missing, unreadable or corrupt marker
    }
}

async function writeFirstRunMarker(hashes) {
    const payload = JSON.stringify(
        { version: 1, hashes: [...new Set(hashes)], updatedAt: new Date().toISOString() },
        null,
        2
    );
    const tmpPath = `${firstRunMarkerPath}.${process.pid}.${crypto.randomBytes(6).toString('hex')}.tmp`;
    try {
        const handle = await fsPromises.open(tmpPath, 'w', 0o600);
        try {
            await handle.writeFile(payload, 'utf8');
            await handle.sync();
        } finally {
            await handle.close();
        }
        await restrictFileMode(tmpPath);
        await fsPromises.rename(tmpPath, firstRunMarkerPath);
        await restrictFileMode(firstRunMarkerPath);
        await fsyncDirectory(path.dirname(firstRunMarkerPath));
    } catch (error) {
        try { await fsPromises.unlink(tmpPath); } catch (cleanupError) { /* gone */ }
        throw error;
    }
}

async function removeFirstRunMarker() {
    try {
        await fsPromises.unlink(firstRunMarkerPath);
        return;
    } catch (error) {
        if (error.code === 'ENOENT') return;
        console.error('[DB] Could not remove the first-run marker:', error.message);
    }
    // Last resort: make the marker certify nothing rather than leaving the
    // final database marked as untouched bootstrap data.
    try {
        await writeFirstRunMarker([]);
    } catch (error) {
        console.error('[DB] Could not neutralize the first-run marker:', error.message);
    }
}

async function readFirstRunDatabaseHash() {
    try {
        return sha256Hex(await fsPromises.readFile(dbPath, 'utf8'));
    } catch (error) {
        if (error.code === 'ENOENT') return null;
        throw error;
    }
}

// First-run reader: used only by the register route when no users exist yet.
// It refuses to replace anything the marker does not certify as the untouched
// bootstrap database, so a lost auth.json can never destroy real data.
async function readDbFirstRun() {
    await dbWriteQueue;
    let rawData;
    try {
        rawData = await fsPromises.readFile(dbPath, 'utf8');
    } catch (error) {
        if (error.code === 'ENOENT') return defaultDb();
        throw new Error(`Database read failed: ${error.message}`);
    }

    const hashes = readFirstRunMarkerHashes();
    if (!hashes || !hashes.includes(sha256Hex(rawData))) {
        throw new HttpError(
            409,
            `database.json already exists at ${dbPath} but it is not the untouched first-run database ` +
            '(the first-run marker is missing or does not match). Registration was refused to avoid ' +
            'destroying real data: restore auth.json from a backup, or move database.json aside if you ' +
            'really want a fresh start.',
            true
        );
    }

    let parsed;
    try {
        parsed = JSON.parse(rawData);
    } catch (error) {
        throw new HttpError(500, `First-run database is not valid JSON: ${error.message}`, true);
    }
    if (parsed && parsed.iv && parsed.data && parsed.authTag) {
        // Bootstrap ciphertext (crash before the account was persisted): the
        // marker certifies it holds default data nobody used.
        return defaultDb();
    }
    return { ...defaultDb(), ...parsed };
}

// Secrets at rest (database, auth, sessions) must not be world-readable.
// chmod is a no-op on Windows, where the OS ACL model applies instead.
const IS_WINDOWS = process.platform === 'win32';

async function restrictFileMode(filePath) {
    if (IS_WINDOWS) return;
    try {
        await fsPromises.chmod(filePath, 0o600);
    } catch (e) {
        // Best effort: never fail a successful write because chmod was refused.
    }
}

// Make the rename durable. Some filesystems refuse fsync on a directory:
// the write itself already succeeded, so that case is best effort.
async function fsyncDirectory(directory) {
    if (IS_WINDOWS) return;
    try {
        const handle = await fsPromises.open(directory, 'r');
        try {
            await handle.sync();
        } finally {
            await handle.close();
        }
    } catch (error) {
        // Directory fsync is unsupported on some filesystems (e.g. network FS).
    }
}

// rename() onto a symlink replaces the link, not its target: a redirected
// database.json would leave the real file stale. Refuse the write instead.
async function assertNotSymlink(targetPath) {
    try {
        const stats = await fsPromises.lstat(targetPath);
        if (stats.isSymbolicLink()) {
            throw new Error(
                `${targetPath} is a symbolic link. Refusing to replace it: the database write could be ` +
                'redirected to another file. Replace the link with a regular file before retrying.'
            );
        }
    } catch (error) {
        if (error.code === 'ENOENT') return;
        throw error;
    }
}

// Atomic writer: ciphertext -> temp file -> fsync -> rename -> fsync directory.
// Failures are propagated to the caller; nothing is swallowed.
async function writeCiphertextAtomic(ciphertext) {
    await assertNotSymlink(dbPath);
    // Unique per process and per write: a fixed temp name lets two instances
    // rename each other's partial file (lost updates, cross-renamed ciphertext).
    const tmpPath = `${dbPath}.${process.pid}.${crypto.randomBytes(6).toString('hex')}.tmp`;

    try {
        // Create the temp file private from the start, then repair the mode on
        // the final path (rename keeps the temp file's permissions).
        const handle = await fsPromises.open(tmpPath, 'w', 0o600);
        try {
            await handle.writeFile(ciphertext, 'utf8');
            await handle.sync();
        } finally {
            await handle.close();
        }
        await restrictFileMode(tmpPath);
        await fsPromises.rename(tmpPath, dbPath);
        await restrictFileMode(dbPath);
        await fsyncDirectory(path.dirname(dbPath));
    } catch (error) {
        try {
            await fsPromises.unlink(tmpPath);
        } catch (cleanupError) {
            // The temp file may not exist (e.g. the directory is read-only).
        }
        throw error;
    }
}

async function writeDb(data, dek) {
    if (!dek) throw new Error('Database encryption key is missing');
    const jsonStr = JSON.stringify(data, null, 2);
    await writeCiphertextAtomic(dbCrypto.encrypt(jsonStr, dek));
}

/**
 * safeWriteDb — Serialized wrapper for writeDb.
 * Queues each write guaranteeing sequential execution.
 * The returned promise rejects when the write fails, so callers (and their
 * HTTP responses) never report success after a failed persist.
 */
function safeWriteDb(data, dek) {
    const operation = dbWriteQueue.then(() => writeDb(data, dek));
    // Keep the queue usable after a failure while propagating the error.
    dbWriteQueue = operation.then(() => undefined, () => undefined);
    return operation;
}

// --- TRANSACTIONAL READ-MODIFY-WRITE ---
// safeWriteDb serializes only the final write. A route that reads, mutates in
// memory and then writes still races with another route doing the same: both
// read the same snapshot and the last write wins (lost update). dbTransaction
// runs the whole cycle in one in-process critical section, so each transaction
// reads the state committed by the previous one.
let dbTxQueue = Promise.resolve();

// An expected HTTP failure inside a transaction (404/400/403...). Throwing it
// aborts the write and is mapped to a JSON error response by the central error
// handler, with the same status and message the route used to return directly.
class HttpError extends Error {
    constructor(status, message, expose = false) {
        super(message);
        this.status = status;
        // expose=true: the message is an operational instruction safe to show
        // to the local user (e.g. "database.json cannot be decrypted..."), not
        // an internal stack trace.
        this.expose = expose;
    }
}

function dbTransaction(dek, mutator) {
    const run = dbTxQueue.then(async () => {
        const db = await readDb(dek);
        const result = await mutator(db);
        await safeWriteDb(db, dek);
        return result;
    });
    // Never poison the queue: a rejected transaction is reported to its caller,
    // while the next transaction still starts from a resolved queue.
    dbTxQueue = run.then(() => undefined, () => undefined);
    return run;
}

// Temp files are named with pid + random suffix. The instance lock guarantees
// no other server is writing this folder, so anything left behind belongs to a
// crashed process and can be removed at startup.
async function cleanupOrphanTempFiles() {
    let entries;
    try {
        entries = await fsPromises.readdir(baseDir);
    } catch (error) {
        return;
    }
    const orphanPattern = /^\.?(?:database\.json|auth\.json|sessions\.json|metaopencoach\.firstrun|metaopencoach\.lock).*\.tmp$/;
    for (const name of entries) {
        if (!orphanPattern.test(name)) continue;
        try {
            await fsPromises.unlink(path.join(baseDir, name));
        } catch (error) {
            // A directory or an already-removed file: nothing to do.
        }
    }
}

function initDb() {
    // Serialized on the same write queue as safeWriteDb: an early registration
    // must not race with the bootstrap write and overwrite it.
    const run = dbWriteQueue.then(async () => {
        await cleanupOrphanTempFiles();
        try {
            const stats = await fsPromises.stat(dbPath);
            if (stats.size > 10 * 1024 * 1024) {
                console.warn(`\n[SCALABILITY WARN] database.json has reached critical size (${(stats.size / 1024 / 1024).toFixed(2)} MB). Memory footprint may cause instability (OOM). Recommended to limit active users per instance.\n`);
            }
            await fsPromises.access(dbPath);
            await restrictFileMode(dbPath);
        } catch (err) {
            if (err.code === 'ENOENT') {
                console.log(`[DB] Database not found at ${dbPath}. Creating new encrypted database...`);
                // The throwaway key is deliberately not persisted: this file is
                // default data only, and its hash in the first-run marker
                // proves that nobody has used it yet.
                const throwawayDek = crypto.randomBytes(32);
                const ciphertext = dbCrypto.encrypt(JSON.stringify(defaultDb(), null, 2), throwawayDek);
                await writeFirstRunMarker([sha256Hex(ciphertext)]);
                await writeCiphertextAtomic(ciphertext);
            }
        }
    });
    dbWriteQueue = run.then(() => undefined, () => undefined);
    return run;
}

// First-run registration writes auth.json and the session before encrypting
// the database. When that encryption fails the account must not survive: a
// user with no encrypted database passes login but every API call fails.
async function rollbackFirstRunUser(username) {
    try {
        const data = JSON.parse(await fsPromises.readFile(authPath, 'utf8'));
        if (data && data.users && Object.prototype.hasOwnProperty.call(data.users, username)) {
            delete data.users[username];
            // Same atomic contract as server-auth: a crash during rollback must
            // never truncate the file that holds the wrapped database keys.
            const tmpPath = `${authPath}.${process.pid}.${crypto.randomBytes(6).toString('hex')}.tmp`;
            const handle = await fsPromises.open(tmpPath, 'w', 0o600);
            try {
                await handle.writeFile(JSON.stringify(data, null, 2), 'utf8');
                await handle.sync();
            } finally {
                await handle.close();
            }
            try {
                await fsPromises.rename(tmpPath, authPath);
                await restrictFileMode(authPath);
            } catch (renameError) {
                try { await fsPromises.unlink(tmpPath); } catch (cleanupError) { /* gone */ }
                throw renameError;
            }
        }
    } catch (e) {
        // The original write error must still reach the client: never mask it.
        console.error('[REGISTER] auth.json rollback failed:', e.message);
    }
}

// --- UTILITY FUNCTIONS ---
function openBrowser(targetPort) {
    const url = `http://localhost:${targetPort || port}`;
    let command;
    switch (process.platform) {
        case 'darwin': command = `open ${url}`; break;
        case 'win32': command = `start "" "${url}"`; break;
        default: command = `xdg-open ${url}`; break;
    }
    console.log(`Executing command to open browser: ${command}`);
    exec(command, (err) => {
        if (err) {
            console.error("Error opening browser automatically:", err);
            console.warn(`Manually open this address in your browser: ${url}`);
        }
    });
}

function redactPII(text, baseUrl) {
    // Use the effective provider URL (the same one the request talks to), not a
    // stale environment default. Localhost providers keep data on-device, so
    // PII redaction is skipped for them.
    const effectiveBaseUrl = baseUrl || process.env.AI_BASE_URL || 'https://api.openai.com/v1';
    if (effectiveBaseUrl.includes('localhost') || effectiveBaseUrl.includes('127.0.0.1')) {
        return text;
    }
    return redactor.redact(text);
}
// NEW: Function to notify clients
function broadcastAnalyticsUpdate() {
    const message = JSON.stringify({ type: 'analytics_update' });
    wss.clients.forEach(client => {
        if (client.readyState === 1) { // WebSocket.OPEN
            client.send(message);
        }
    });
    console.log("Analytics update notification sent to all clients.");
}

// --- MIDDLEWARE ---
const publicPath = path.join(__dirname, 'public');
app.use(express.static(publicPath));
// FIX: 50KB limit for JSON body to prevent token-stuffing and silent 413 crashes.
app.use(express.json({ limit: '50kb' }));

// Express 4 does not forward rejected async handlers to the error middleware.
// Wrap every async route so a failed read/write becomes a 5xx JSON response
// instead of a hung request or a silent fallback.
const asyncHandler = (fn) => (req, res, next) =>
    Promise.resolve(fn(req, res, next)).catch(next);

app.use((req, res, next) => {
    if (req.path.startsWith('/api/auth') || req.path.startsWith('/api/public')) {
        return next();
    }
    const token = req.headers['authorization']?.split(' ')[1];
    if (token) {
        const dek = auth.getSessionDEK(token);
        if (dek) {
            req.dek = dek;
            req.userToken = token;
            return next();
        }
    }
    // Allow static files and HTML pages to load without auth, only block API
    if (!req.path.startsWith('/api/')) {
        return next();
    }
    // Check if auth file has users, if not, it's first run
    if (!auth.hasUsers()) {
        res.status(401).json({ error: 'First run', code: 'FIRST_RUN' });
        return;
    }
    res.status(401).json({ error: 'Unauthorized' });
});

let registerChain = Promise.resolve();

// Serialize registrations: the "no users yet" check and the first database
// encryption must form one critical section inside this process.
function serializeRegistration(task) {
    const run = registerChain.then(task, task);
    registerChain = run.then(() => undefined, () => undefined);
    return run;
}

async function handleRegister(req, res) {
    const { username, password } = req.body || {};
    if (!username || !password) {
        return res.status(400).json({ error: 'Username and password required' });
    }

    if (auth.hasUsers()) {
        // Existing installation: only an authenticated session may add an
        // account, and it must reuse the DEK already protecting the database.
        const token = req.headers['authorization']?.split(' ')[1];
        const dek = auth.getSessionDEK(token);
        if (!dek) return res.status(401).json({ error: 'Unauthorized' });

        let result;
        try {
            result = await auth.registerUser(username, password, dek);
        } catch (e) {
            return res.status(400).json({ error: e.message });
        }
        // Deliberately do not read or rewrite database.json: it already holds
        // data encrypted with this same DEK.
        return res.json({ message: 'User registered', token: result.sessionToken });
    }

    // First run: the marker must certify the current database as the untouched
    // bootstrap (or there must be no database at all) before anything is
    // overwritten. A mismatch is real data: refuse with an operational error.
    const database = await readDbFirstRun();

    // Order matters: encrypt and persist the database BEFORE creating the
    // account. The marker is extended first, so a crash after the DB write but
    // before the account lets the next first-run recognise its own ciphertext;
    // a crash before the DB write still matches the old hash.
    const dek = auth.generateDEK();
    const ciphertext = dbCrypto.encrypt(JSON.stringify(database, null, 2), dek);
    const previousHash = await readFirstRunDatabaseHash();
    const pendingHashes = previousHash ? [previousHash] : [];
    pendingHashes.push(sha256Hex(ciphertext));
    await writeFirstRunMarker(pendingHashes);
    await writeCiphertextAtomic(ciphertext);

    let result;
    try {
        result = await auth.registerUser(username, password, dek);
    } catch (registerError) {
        // No account can unlock the database we just wrote: remove it so the
        // next attempt starts from a clean first run, then report the failure.
        await rollbackFirstRunUser(username);
        try {
            await fsPromises.unlink(dbPath);
        } catch (cleanupError) {
            if (cleanupError.code !== 'ENOENT') {
                console.error('[REGISTER] first-run database rollback failed:', cleanupError.message);
            }
        }
        // The bootstrap marker no longer describes an on-disk database.
        await removeFirstRunMarker();
        return res.status(400).json({ error: registerError.message });
    }
    // The account can unlock the database now: first-run protection is over.
    await removeFirstRunMarker();
    res.json({ message: 'User registered', token: result.sessionToken });
}

app.post('/api/auth/register', asyncHandler((req, res) =>
    serializeRegistration(() => handleRegister(req, res))
));

// FIX VUL-002: login handler becomes async to await verifyUser (now non-blocking)
app.post('/api/auth/login', async (req, res) => {
    const { username, password } = req.body;
    try {
        const result = await auth.verifyUser(username, password);
        res.json({ message: 'Login successful', token: result.sessionToken });
    } catch (e) {
        res.status(401).json({ error: e.message });
    }
});

app.post('/api/auth/logout', (req, res) => {
    const token = req.headers['authorization']?.split(' ')[1];
    auth.logout(token);
    res.json({ message: 'Logged out' });
});

app.get('/api/auth/status', (req, res) => {
    const hasUsers = auth.hasUsers();
    res.json({ hasUsers });
});


// ====================================================================================
// =================== SOURCE OF TRUTH FOR PROFILE QUESTIONS =====================
// ====================================================================================
// ── ANALYTICS DEBOUNCE (prevents OOM on batch I/O) ──────────────
let analyticsTimer = null;
function scheduleAnalyticsRecalculation(dek) {
    if (analyticsTimer) clearTimeout(analyticsTimer);
    analyticsTimer = setTimeout(async () => {
        analyticsTimer = null;
        try {
            // Its own transaction, outside any other critical section: it
            // re-reads the latest state and never overwrites concurrent
            // mutations with a stale snapshot.
            await dbTransaction(dek, (currentDb) => {
                analyticsEngine.runFullRecalculation(currentDb);
            });
            broadcastAnalyticsUpdate();
        } catch(e) {
            console.warn('[ANALYTICS] Recalculation error:', e.message);
        }
    }, 1500);
}
// ────────────────────────────────────────────────────────────────

const PROFILE_QUESTIONS = __PROFILE_QUESTIONS_PLACEHOLDER__;


// =================== SYSTEM PROMPT: CALICOACH 1.0 =====================================
// ====================================================================================
const SYSTEM_PROMPT = `__SYSTEM_PROMPT_PLACEHOLDER__`;
// ====================================================================================
// --- API ENDPOINTS ---
// =================== AGNOSTIC AI ENDPOINTS =========================================
app.get('/api/settings/ai-config', asyncHandler(async (req, res) => {
    const db = await readDb(req.dek);
    const settings = db.settings || {};
    // The stored secret never leaves the server: the page only learns whether a
    // key exists, so a hostile page or a leaking response cannot read it back.
    res.json({
        apiKey: '',
        hasApiKey: Boolean(settings.apiKey),
        aiProvider: settings.aiProvider || 'lmstudio',
        aiBaseUrl: settings.aiBaseUrl || 'http://localhost:1234/v1',
        aiModel: settings.aiModel || 'qwen3.5-2b',
        configDone: !!settings.configDone
    });
}));

app.post('/api/settings/ai-config', asyncHandler(async (req, res) => {
    const { apiKey, aiProvider, aiBaseUrl, aiModel } = req.body;
    const nextProvider = aiProvider || 'openai';
    const validation = validateAiBaseUrl(aiBaseUrl || 'https://api.openai.com/v1');
    if (!validation.ok) {
        return res.status(400).json({ error: validation.error });
    }
    const nextBaseUrl = validation.url;
    const submittedKey = typeof apiKey === 'string' ? apiKey.trim() : '';

    // A non-string aiModel (number, object) used to crash .trim() with a 500.
    // It is a client error: reject it explicitly.
    let nextModel = 'gpt-4o-mini';
    if (aiModel !== undefined && aiModel !== null && aiModel !== '') {
        if (typeof aiModel !== 'string') {
            return res.status(400).json({ error: 'aiModel must be a string.' });
        }
        nextModel = aiModel.trim() || 'gpt-4o-mini';
    }

    const hasApiKey = await dbTransaction(req.dek, (db) => {
        const storedSettings = db.settings || {};
        const storedKey = storedSettings.apiKey || '';
        // An empty key keeps the stored one only for the same endpoint: a key
        // issued by one service must never be sent to another provider/base URL.
        const storedValidation = validateAiBaseUrl(storedSettings.aiBaseUrl || '');
        const sameEndpoint = storedSettings.aiProvider === nextProvider
            && storedValidation.ok
            && storedValidation.url === nextBaseUrl;
        const effectiveKey = submittedKey || (sameEndpoint ? storedKey : '');

        db.settings = {
            ...storedSettings,
            apiKey: effectiveKey,
            aiProvider: nextProvider,
            aiBaseUrl: nextBaseUrl,
            aiModel: nextModel,
            configDone: true
        };
        return Boolean(effectiveKey);
    });
    res.json({
        message: 'AI configuration saved successfully!',
        hasApiKey
    });
}));

app.get('/api/users', asyncHandler(async (req, res) => {
    const db = await readDb(req.dek);
    res.json(db.users);
}));

app.get('/api/users/:id', asyncHandler(async (req, res) => {
    const db = await readDb(req.dek);
    const user = db.users.find(u => u.id === req.params.id);
    if (!user) return res.status(404).json({ error: "User not found" });
    res.json(user);
}));

app.post('/api/users', asyncHandler(async (req, res) => {
    const newUser = req.body;
    await dbTransaction(req.dek, (db) => {
        if (db.users.some(u => u.id === newUser.id)) {
            throw new HttpError(400, "User ID already exists.");
        }

        newUser.chatHistory = [];
        newUser.longTermSummary = "";
        newUser.createdAt = Date.now();
        newUser.progressData = { weightHistory: [], performanceHistory: [], adherenceHistory: [] };
        newUser.riskFactors = { lastUpdate: null, adherenceScore: 0, progressScore: 0, engagementScore: 0, riskLevel: 'medium', predictedChurnDate: null };

        // Logica di salvataggio più robusta
        const benchmarkProfile = { initialWeight: 0, targetWeight: 0 };
        const goalKey = (process.env.PRIMARY_GOAL_KEY || 'weight').toLowerCase();

        for (const [key, value] of Object.entries(newUser.profile || {})) {
            const lowerKey = key.toLowerCase();
            if (lowerKey.includes(goalKey) || lowerKey.includes('peso')) {
                const parsedVal = parseFloat(value);
                if (!isNaN(parsedVal)) {
                    if (benchmarkProfile.initialWeight === 0) benchmarkProfile.initialWeight = parsedVal;
                    benchmarkProfile.targetWeight = parsedVal;
                }
            }
        }
        newUser.benchmarkProfile = benchmarkProfile;

        db.users.push(newUser);
    });
    // A new client changes global analytics: recalculate like delete/chat/progress.
    scheduleAnalyticsRecalculation(req.dek);
    res.status(201).json(newUser);
}));

app.put('/api/users/:id', asyncHandler(async (req, res) => {
    await dbTransaction(req.dek, (db) => {
        const userIndex = db.users.findIndex(u => u.id === req.params.id);
        if (userIndex === -1) throw new HttpError(404, "User not found");

        const existingUser = db.users[userIndex];
        const updatedUser = { ...existingUser, ...req.body, id: req.params.id };

        if (!updatedUser.benchmarkProfile) {
            updatedUser.benchmarkProfile = { initialWeight: 0, targetWeight: 0 };
        }
        // Guard: an imported/partial user may have no profile object.
        if (!updatedUser.profile || typeof updatedUser.profile !== 'object') {
            throw new HttpError(400, "Profile data is required to update a user.");
        }
        const targetWeightRaw = updatedUser.profile['3_obiettivo_peso'];
        if (targetWeightRaw !== undefined && targetWeightRaw !== null && targetWeightRaw !== '') {
            const parsedTarget = parseFloat(targetWeightRaw);
            if (!Number.isNaN(parsedTarget)) {
                updatedUser.benchmarkProfile.targetWeight = parsedTarget;
            }
        }

        db.users[userIndex] = updatedUser;
    });
    res.json({ message: "Profile updated!" });
}));

app.delete('/api/users/:id', asyncHandler(async (req, res) => {
    await dbTransaction(req.dek, (db) => {
        const initialLength = db.users.length;
        db.users = db.users.filter(u => u.id !== req.params.id);
        if (db.users.length === initialLength) throw new HttpError(404, "User not found");
    });
    scheduleAnalyticsRecalculation(req.dek);
    res.json({ message: "User deleted" });
}));

app.get('/api/database', asyncHandler(async (req, res) => {
    // Removed console.log to avoid log flooding in production
    const db = await readDb(req.dek);
    // The page shows/copies the whole database: the stored secret must never
    // travel in that response. Only its existence leaves the server.
    res.json({
        ...db,
        settings: {
            ...(db.settings || {}),
            apiKey: '',
            hasApiKey: Boolean(db.settings && db.settings.apiKey)
        }
    });
}));

// Accept only real calendar dates in YYYY-MM-DD form. "2026-02-30" and any
// free-form string from the client fall back to the server's current date.
function normalizeIsoDate(value) {
    if (typeof value !== 'string') return null;
    const text = value.trim();
    if (!/^\d{4}-\d{2}-\d{2}$/.test(text)) return null;
    const parsed = new Date(`${text}T00:00:00Z`);
    if (Number.isNaN(parsed.getTime())) return null;
    if (parsed.toISOString().slice(0, 10) !== text) return null;
    return text;
}

// Settimana ISO con anno ISO: il 31/12/2026 e l'1/1/2027 sono entrambi
// 2026-W53. Usare l'anno di calendario creerebbe una settimana 2027-W53
// inesistente e il controllo duplicato lascerebbe passare due check-in.
function isoWeekFromDate(value) {
    const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(value || ''));
    if (!match) return null;
    const day = new Date(Date.UTC(Number(match[1]), Number(match[2]) - 1, Number(match[3])));
    if (Number.isNaN(day.getTime())) return null;
    const weekday = (day.getUTCDay() + 6) % 7;
    day.setUTCDate(day.getUTCDate() - weekday + 3); // giovedi' della settimana ISO
    const isoYear = day.getUTCFullYear();
    const jan4 = new Date(Date.UTC(isoYear, 0, 4));
    const jan4Weekday = (jan4.getUTCDay() + 6) % 7;
    const week1Thursday = new Date(Date.UTC(isoYear, 0, 4 - jan4Weekday + 3));
    const week = 1 + Math.round((day.getTime() - week1Thursday.getTime()) / 604800000);
    return { year: isoYear, week: week };
}

function isoWeekKey(value) {
    const info = isoWeekFromDate(value);
    return info ? `${info.year}-W${String(info.week).padStart(2, '0')}` : null;
}

// Data di calendario locale in "YYYY-MM-DD" (non UTC: il check-in e' un
// evento del giorno locale).
function localCalendarDate(date) {
    const year = date.getFullYear();
    const month = String(date.getMonth() + 1).padStart(2, '0');
    const day = String(date.getDate()).padStart(2, '0');
    return `${year}-${month}-${day}`;
}

// Chiave settimana di una voce storica: la data vince quando c'e', perche'
// le voci salvate dal vecchio server possono avere un week con anno errato.
// Senza data resta il week legacy, leggibile com'era.
function entryWeekKey(entry) {
    const entryDate = normalizeIsoDate(entry && entry.date);
    if (entryDate) return isoWeekKey(entryDate);
    return entry && entry.week ? entry.week : null;
}

// Helper function: calls LLM API with built-in https/http module (pkg compatible)
function llmPost(url, body, headers, timeoutMs) {
  return new Promise((resolve, reject) => {
    const parsed = new URL(url);
    const transport = parsed.protocol === 'https:' ? require('https') : require('http');
    const postData = JSON.stringify(body);
    let safeHostname = parsed.hostname;
    // Force IPv4 to avoid ECONNREFUSED ::1 with local models (LM Studio/Ollama)
    if (safeHostname === 'localhost') safeHostname = '127.0.0.1';

    const options = {
      hostname: safeHostname,
      port: parsed.port || (parsed.protocol === 'https:' ? 443 : 80),
      path: parsed.pathname + (parsed.search || ''),
      method: 'POST',
      headers: { ...headers, 'Content-Length': Buffer.byteLength(postData) }
    };
    const req = transport.request(options, (res) => {
      let data = '';
      res.on('data', chunk => { data += chunk; });
      res.on('end', () => {
        let parsed;
        try {
          parsed = JSON.parse(data);
        } catch (e) {
          return reject(new Error(`JSON parse error: ${data.slice(0, 200)}...`));
        }
        // A provider error is still HTTP traffic: treat any 4xx/5xx as a failure
        // instead of reporting success just because the socket answered.
        if (res.statusCode >= 400) {
          const detail = (parsed && (parsed.error?.message || parsed.error || parsed.message)) || data.slice(0, 200);
          return reject(new Error(`HTTP ${res.statusCode}: ${typeof detail === 'string' ? detail : JSON.stringify(detail)}`));
        }
        resolve({ data: parsed, status: res.statusCode });
      });
    });
    req.on('error', reject);
    if (timeoutMs) req.setTimeout(timeoutMs, () => { req.destroy(); reject(new Error('timeout')); });
    req.write(postData);
    req.end();
  });
}

// --- AI PROVIDER ADAPTERS -------------------------------------------------
const ANTHROPIC_VERSION = '2023-06-01';
const ANTHROPIC_DEFAULT_MAX_TOKENS = 4096;

// Only http/https provider URLs without embedded credentials are accepted.
// This blocks file:, ftp:, javascript: and user:pass@host from being fetched.
function validateAiBaseUrl(rawUrl) {
    let parsed;
    try {
        parsed = new URL(String(rawUrl || ''));
    } catch (e) {
        return { ok: false, error: 'AI base URL is not a valid URL.' };
    }
    if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
        return { ok: false, error: 'AI base URL must use http or https.' };
    }
    if (parsed.username || parsed.password) {
        return { ok: false, error: 'AI base URL must not contain credentials.' };
    }
    return { ok: true, url: parsed.toString().replace(/\/+$/, '') };
}

// AI_API_KEY from the environment is a fallback for the endpoint it belongs
// to. It must never be forwarded to a provider/base URL saved later: the
// effective endpoint has to be exactly the environment one.
const PROVIDER_DEFAULT_BASE_URLS = {
    openai: 'https://api.openai.com/v1',
    anthropic: 'https://api.anthropic.com/v1',
    lmstudio: AI_BASE_URL_DEFAULT
};

function environmentAiEndpoint() {
    const provider = process.env.AI_PROVIDER || 'openai';
    const baseUrl = process.env.AI_BASE_URL
        || PROVIDER_DEFAULT_BASE_URLS[provider]
        || 'https://api.openai.com/v1';
    return { provider, baseUrl };
}

function envApiKeyFor(provider, baseUrl) {
    const envKey = process.env.AI_API_KEY || '';
    if (!envKey) return '';
    const envEndpoint = environmentAiEndpoint();
    if (provider !== envEndpoint.provider) return '';
    const envValidation = validateAiBaseUrl(envEndpoint.baseUrl);
    const requestedValidation = validateAiBaseUrl(baseUrl);
    if (!envValidation.ok || !requestedValidation.ok) return '';
    if (envValidation.url !== requestedValidation.url) return '';
    return envKey;
}

// Build the provider-specific request. OpenAI-compatible providers (LM Studio,
// OpenAI, Google's OpenAI endpoint, ...) keep /chat/completions and Bearer auth.
// Anthropic uses /messages, x-api-key, anthropic-version and a top-level system.
// Append the provider endpoint to the base URL through URL parsing, so a base
// URL carrying a query string (e.g. ?tenant=x) keeps its path intact instead of
// becoming "...?tenant=x/chat/completions".
function joinAiEndpoint(baseUrl, endpointPath) {
    const parsed = new URL(String(baseUrl));
    parsed.pathname = parsed.pathname.replace(/\/+$/, '') + endpointPath;
    parsed.hash = '';
    return parsed.toString();
}

function buildAiRequest(provider, baseUrl, apiKey, openaiBody) {
    if (provider === 'anthropic') {
        const systemParts = [];
        const chatMessages = [];
        for (const msg of (openaiBody.messages || [])) {
            if (msg.role === 'system') {
                systemParts.push(msg.content);
            } else {
                chatMessages.push({
                    role: msg.role === 'assistant' ? 'assistant' : 'user',
                    content: msg.content
                });
            }
        }
        // Anthropic rejects a conversation that starts with an assistant turn.
        // The sliding window can begin mid-conversation, so drop the leading
        // assistant messages while keeping order and content of the rest.
        while (chatMessages.length > 0 && chatMessages[0].role === 'assistant') {
            chatMessages.shift();
        }
        const body = {
            model: openaiBody.model,
            max_tokens: openaiBody.max_tokens || ANTHROPIC_DEFAULT_MAX_TOKENS,
            messages: chatMessages
        };
        if (systemParts.length > 0) body.system = systemParts.join('\n\n');
        if (typeof openaiBody.temperature === 'number') body.temperature = openaiBody.temperature;
        const headers = {
            'anthropic-version': ANTHROPIC_VERSION,
            'Content-Type': 'application/json'
        };
        // No key means no Authorization-like header: never send an empty or
        // inherited secret to an endpoint that was not configured with one.
        if (apiKey) headers['x-api-key'] = apiKey;
        return {
            url: joinAiEndpoint(baseUrl, '/messages'),
            headers,
            body
        };
    }
    const headers = { 'Content-Type': 'application/json' };
    if (apiKey) headers['Authorization'] = `Bearer ${apiKey}`;
    return {
        url: joinAiEndpoint(baseUrl, '/chat/completions'),
        headers,
        body: openaiBody
    };
}

// Normalize the provider response to plain text.
function extractAiText(provider, data) {
    if (provider === 'anthropic') {
        if (data && Array.isArray(data.content)) {
            return data.content
                .filter(block => block && block.type === 'text' && typeof block.text === 'string')
                .map(block => block.text)
                .join('');
        }
        return '';
    }
    const choice = data && data.choices && data.choices[0];
    return choice && choice.message ? choice.message.content : undefined;
}
// -------------------------------------------------------------------------

// Background RAG Compression
async function compressUserMemory(userId, apiKey, baseUrl, modelName, dek, provider) {
    try {
        const db = await readDb(dek);
        const userIndex = db.users.findIndex(u => u.id === userId);
        if (userIndex === -1) return;
        const user = db.users[userIndex];
        
        // Compress everything except the last 4 messages
        const messagesToCompress = user.chatHistory.slice(0, -4);
        if (messagesToCompress.length === 0) return;

        const chatLog = messagesToCompress.map(m => `${m.role}: ${m.content}`).join('\n');
        const compressionPrompt = `
The following is a chat history between a sports AI Coach and athlete ${user.name}.
Previous historical summary:
"""
${user.longTermSummary || "None."}
"""

New messages for update:
"""
${chatLog}
"""

I ask you to update the "Previous historical summary" by integrating any FUNDAMENTAL information extracted from the "New messages" (e.g., injuries, diet changes, important training plan variations, logistical problems). 
RIGOROUSLY DISCARD all chatter, greetings, generic encouragements, and daily training tables. The goal is to maintain absolute brevity (maximum 10-15 bullet points).
Respond EXCLUSIVELY with the new updated summary. Do not include preambles or greetings.
`;
        const payload = {
            model: modelName,
            messages: [{ role: "system", content: "Sei un analista di dati sportivi. Il tuo unico compito è aggiornare concisamente un riassunto medico/tecnico." }, { role: "user", content: compressionPrompt }],
            temperature: 0.1
        };

        const aiRequest = buildAiRequest(provider, baseUrl, apiKey, payload);
        const response = await llmPost(
            aiRequest.url,
            aiRequest.body,
            aiRequest.headers,
            30000
        );
        const rawSummary = extractAiText(provider, response.data);
        const newSummary = typeof rawSummary === 'string' ? rawSummary.trim() : "";
                           
        if (newSummary) {
            // The LLM call above is slow: re-read the latest state inside a
            // transaction instead of writing back the pre-call snapshot.
            const uncompressedStartTimestamp = user.chatHistory[user.chatHistory.length - 4].timestamp;
            await dbTransaction(dek, (freshDb) => {
                const freshUserIndex = freshDb.users.findIndex(u => u.id === userId);
                if (freshUserIndex === -1) return;
                const freshUser = freshDb.users[freshUserIndex];
                freshUser.longTermSummary = newSummary;
                freshUser.chatHistory = (freshUser.chatHistory || []).filter(m => m.timestamp >= uncompressedStartTimestamp);
                freshDb.users[freshUserIndex] = freshUser;
            });
            console.log(`[RAG] Memory compression executed for User ${userId.slice(0,8)}. History updated.`);
        }
    } catch(e) {
        console.error(`[RAG] Error during memory compression for User ${userId}:`, e.message);
    }
}

// ====== ENDPOINT TEST AI (richiede una sessione valida) ======
app.post('/api/settings/test-ai', asyncHandler(async (req, res) => {
  // Auth is mandatory: without a DEK we must never touch the database, and an
  // unauthenticated caller must never make the server fetch an arbitrary URL.
  if (!req.dek) {
    return res.status(401).json({ error: 'Unauthorized' });
  }
  const db = await readDb(req.dek);
  const settings = db.settings || {};

  const requestedBaseUrl = req.body.aiBaseUrl || settings.aiBaseUrl || process.env.AI_BASE_URL || 'https://api.openai.com/v1';
  const modelName = req.body.aiModel || settings.aiModel || process.env.AI_MODEL || 'gpt-4o-mini';
  const provider = req.body.aiProvider || settings.aiProvider || process.env.AI_PROVIDER || 'openai';

  const validation = validateAiBaseUrl(requestedBaseUrl);
  if (!validation.ok) {
    return res.status(400).json({ error: validation.error });
  }
  const baseUrl = validation.url;

  if (typeof modelName !== 'string' || !modelName.trim()) {
    return res.status(400).json({ error: 'aiModel must be a non-empty string.' });
  }

  // Same guard as POST /api/settings/ai-config: a saved key is bound to the
  // provider + base URL it was configured for. An empty apiKey must never make
  // the server forward that saved secret to a different host. The environment
  // key is only inherited when the endpoint is exactly the environment one.
  const storedValidation = validateAiBaseUrl(settings.aiBaseUrl || '');
  const sameEndpoint = settings.aiProvider === provider
      && storedValidation.ok
      && storedValidation.url === baseUrl;
  const submittedKey = typeof req.body.apiKey === 'string' ? req.body.apiKey.trim() : '';
  const storedKey = sameEndpoint ? (settings.apiKey || '') : '';
  // A different endpoint without a key is not malformed input: the request is
  // attempted without Authorization and may fail upstream (never a false 400).
  const apiKey = submittedKey || storedKey || envApiKeyFor(provider, baseUrl);

  try {
    const aiRequest = buildAiRequest(provider, baseUrl, apiKey, {
      model: modelName,
      messages: [{ role: "user", content: "Ping" }],
      max_tokens: 16
    });
    const response = await llmPost(aiRequest.url, aiRequest.body, aiRequest.headers, 15000);
    const text = extractAiText(provider, response.data);
    if (typeof text !== 'string' || !text.trim()) {
      return res.status(502).json({
        error: `Test failed: the provider answered HTTP ${response.status} without a chat completion for model '${modelName}'.`
      });
    }
    res.json({ message: `Test passed! The AI provider responds correctly (model '${modelName}').` });
  } catch (error) {
    res.status(500).json({ error: `Test failed: ${error.message}` });
  }
}));

// ====== ENDPOINT /api/chat AGNOSTICO E CON RAG VETTORIALE ======
app.post('/api/chat', asyncHandler(async (req, res) => {
  const db = await readDb(req.dek);
  const settings = db.settings || {};

  // Saved settings win over environment defaults; the generated .env is only a
  // fallback so the settings page always controls the effective provider.
  const provider = settings.aiProvider || process.env.AI_PROVIDER || 'openai';
  const baseUrl = settings.aiBaseUrl || process.env.AI_BASE_URL || 'https://api.openai.com/v1';
  // A key saved with a different endpoint (ai-config clears it when the
  // endpoint changes) must not fall back to the environment secret for the
  // new host: AI_API_KEY applies only to its own environment endpoint.
  const apiKey = settings.apiKey || envApiKeyFor(provider, baseUrl);
  const modelName = settings.aiModel || process.env.AI_MODEL || 'gpt-4o-mini';

  // A corrupted/imported database could hold a non-string model: that is a
  // client-visible configuration error, not a 500 from the provider call.
  if (typeof modelName !== 'string' || !modelName.trim()) {
     return res.status(400).json({ error: 'aiModel must be a non-empty string.' });
  }

  // The same URL validation as test-ai: an ftp:/file:/credential URL that was
  // stored (or injected via the environment) must never be fetched.
  const baseUrlValidation = validateAiBaseUrl(baseUrl);
  if (!baseUrlValidation.ok) {
     return res.status(400).json({ error: baseUrlValidation.error });
  }

  if (!apiKey && !baseUrl.includes('localhost') && !baseUrl.includes('127.0.0.1')) {
     return res.status(400).json({ error: 'API key is not configured.' });
  }
  
  const { userId, message } = req.body;
  // FIX: Truncate user message to 4000 chars (~1000 tokens) to prevent
  // token-stuffing and excessive payloads to LLM APIs.
  const MAX_MESSAGE_CHARS = 4000;
  const sanitizedMessage = (message || '').slice(0, MAX_MESSAGE_CHARS);

  const user = db.users.find(u => u.id === userId);
  if (!user) return res.status(404).json({ error: 'User not found.' });
  if (!user.chatHistory) { user.chatHistory = []; }

  const profileContext = PROFILE_QUESTIONS.map(q => {
      const value = (user.profile && user.profile[q.key]) ? user.profile[q.key].trim() : 'Not specified';
      return `- ${q.title}: ${value}`;
  }).join('\n');
  
  let dynamicDataContext = '# UPDATED DYNAMIC DATA (LAST CHECK-IN)';
  const { progressData } = user;
  let hasDynamicData = false;

  if (progressData && progressData.weightHistory && progressData.weightHistory.length > 0) {
      const lastWeightEntry = progressData.weightHistory[progressData.weightHistory.length - 1];
      dynamicDataContext += `\n- Last Recorded Weight: ${lastWeightEntry.weight || 'N/A'} kg`;
      if (lastWeightEntry.bodyFat) {
          dynamicDataContext += ` (Body Fat: ${lastWeightEntry.bodyFat} %)`;
      }
      hasDynamicData = true;
  }

  if (progressData && progressData.adherenceHistory && progressData.adherenceHistory.length > 0) {
      const lastAdherenceEntry = progressData.adherenceHistory[progressData.adherenceHistory.length - 1];
      if (lastAdherenceEntry.stressLevel) {
           dynamicDataContext += `\n- Stress Level (last week): ${lastAdherenceEntry.stressLevel}/10`;
      }
      if (lastAdherenceEntry.sleepHours) {
           dynamicDataContext += `\n- Sleep Hours (avg last week): ${lastAdherenceEntry.sleepHours} h`;
      }
      if (lastAdherenceEntry.rpe) {
           dynamicDataContext += `\n- Avg RPE (last week): ${lastAdherenceEntry.rpe}/10`;
      }
      hasDynamicData = true;
  }

  if (!hasDynamicData) {
      dynamicDataContext += '\nNo dynamic data recorded yet.';
  }
  
  // PII Redaction (uses the same effective baseUrl as the request below)
  const redactedUserMsg = redactPII(sanitizedMessage, baseUrl);
  const redactedProfileContext = redactPII(profileContext, baseUrl);
  const redactedDynamicData = redactPII(dynamicDataContext, baseUrl);

  const personalizedContext = (PERSONALIZED_CONTEXT_BASE || "")
    .replace('${user.name}', user.name)
    .replace('${profileContext}', redactedProfileContext)
    .replace('${dynamicDataContext}', redactedDynamicData)
    .replace('${user.longTermSummary}', user.longTermSummary ? redactPII(user.longTermSummary, baseUrl) : "No relevant historical data extracted yet.")
    + `\n\nRemember to start your response addressing ${user.name} and always sign with "- [APP_NAME]".`;



  // ── SLIDING WINDOW + RAG ──────────────────────────────────
  const TOKEN_BUDGET = 9000;
  const estimateTokens = (str) => Math.ceil((str || '').length / 4);

  const fullHistory = user.chatHistory || [];
  const windowMessages = [];
  let usedTokens = estimateTokens(SYSTEM_PROMPT) + estimateTokens(personalizedContext);

  // 1. Fill window from most recent messages
  for (let i = fullHistory.length - 1; i >= 0; i--) {
    const t = estimateTokens(fullHistory[i].content);
    if (usedTokens + t > TOKEN_BUDGET) break;
    windowMessages.unshift(fullHistory[i]);
    usedTokens += t;
  }

  // 2. Messages outside window → RAG candidates
  const windowSet = new Set(windowMessages.map((_, idx) =>
    fullHistory.length - windowMessages.length + idx));
  const ragCandidates = fullHistory.filter((_, idx) => !windowSet.has(idx));

  // 3. If there are RAG candidates and current message has semantic meaning
  let ragContext = '';
  if (ragCandidates.length > 0) {
    try {
      const currentSettings = db.settings || {};
      const ragBaseUrl = currentSettings.aiBaseUrl || AI_BASE_URL_DEFAULT;
      const ragApiKey  = currentSettings.apiKey    || '';
      const ragModel   = currentSettings.aiModel   || AI_MODEL_DEFAULT;

      const queryVec = await ragEngine.generateEmbedding(
        sanitizedMessage, ragBaseUrl, ragApiKey, ragModel);

      // Assign dummy embedding if missing (degraded mode)
      const candidatesWithVec = ragCandidates
        .filter(m => Array.isArray(m.embedding) && m.embedding.length > 0)
        .map(m => ({ content: redactPII(m.content, baseUrl), role: m.role, embedding: m.embedding }));

      if (candidatesWithVec.length > 0) {
        const topK = ragEngine.getTopK(queryVec, candidatesWithVec, 5);
        if (topK.length > 0) {
          ragContext = '\n\n## RELEVANT HISTORY (from previous sessions)\n'
            + topK.map(r => `[${r.role.toUpperCase()}]: ${r.content}`).join('\n---\n') + '\n---';
        }
      }
    } catch (ragErr) {
      console.warn('[RAG WARN] Historical retrieval failed:', ragErr.message);
    }
  }

  // 4. Assembla i messaggi finali
  const finalSystemPrompt = SYSTEM_PROMPT + personalizedContext + ragContext;
  
  const messagesPayload = [
    { role: 'system', content: finalSystemPrompt },
    ...windowMessages.map(m => ({
        role: m.role === 'assistant' ? 'assistant' : 'user',
        content: redactPII(m.content, baseUrl)
    })),
    { role: 'user', content: redactedUserMsg }
  ];
  // ────────────────────────────────────────────────────────────
  


  try {
    console.log(`[CHAT] Sending request to ${modelName}. Cold start possible (max wait 4 min)...`);
    const aiRequest = buildAiRequest(provider, baseUrl, apiKey, {
      model: modelName,
      messages: messagesPayload,
      temperature: 1
    });
    const response = await llmPost(aiRequest.url, aiRequest.body, aiRequest.headers, 240000);

    const aiReply = extractAiText(provider, response.data) || "Error: Invalid response from LLM API.";

    // Persist in a transaction. The LLM call above can take minutes, so the
    // snapshot read before it is stale: re-read the latest state inside the
    // critical section instead of overwriting concurrent mutations.
    const messagesToAppend = [
      { role: "user", content: sanitizedMessage, timestamp: Date.now(), embedding: [] },
      { role: "assistant", content: aiReply, timestamp: Date.now(), embedding: [] }
    ];
    let chatLength;
    try {
        chatLength = await dbTransaction(req.dek, (freshDb) => {
            const freshUserIndex = freshDb.users.findIndex(u => u.id === userId);
            // The user was deleted while the coach was answering: do not resurrect
            // it (or any other deleted data) by writing back the stale snapshot.
            if (freshUserIndex === -1) return 0;
            const freshUser = freshDb.users[freshUserIndex];
            if (!Array.isArray(freshUser.chatHistory)) freshUser.chatHistory = [];
            freshUser.chatHistory.push(...messagesToAppend);
            // Length before the trim drives the compression cadence: after the
            // trim it is capped at 40 and would compress on every message.
            const appendedLength = freshUser.chatHistory.length;

            // FIX: DB scalability limitation (Sliding Window to reduce memory footprint)
            const MAX_CHAT_HISTORY = 40; // Keep only last 40 messages per user to prevent OOM kill on flat 50MB+ file
            if (freshUser.chatHistory.length > MAX_CHAT_HISTORY) {
                freshUser.chatHistory = freshUser.chatHistory.slice(-MAX_CHAT_HISTORY);
            }

            analyticsEngine.calculateRiskFactors(freshUser);
            freshDb.users[freshUserIndex] = freshUser;
            return appendedLength;
        });
    } catch (persistError) {
        // The LLM answered but the write failed: say so instead of blaming the
        // provider, and keep the generated reply in the response.
        console.error('[CHAT] Persistence failed:', persistError.message || persistError);
        return res.status(500).json({
            error: 'The coach reply was generated but could not be saved. Please retry.',
            reply: aiReply
        });
    }
    // Immediate response to client — we DON'T wait for embeddings

    // FIX: Anonymized log: doesn't expose username in clear in production logs.
    console.log(`[CHAT] Response generated for userId: ${userId.slice(0,8)}...`);

    // Persist before answering: a failed write (thrown above) surfaces as a 5xx,
    // not as a successful reply whose data was never saved.
    res.json({ reply: aiReply });

    // Update embeddings in background (fire-and-forget). Generate the vectors
    // first (network), then commit them in a transaction so the write uses the
    // latest state instead of a snapshot captured before the network call.
    setImmediate(async () => {
      try {
        const uEmb = await ragEngine.generateEmbedding(sanitizedMessage, baseUrl, apiKey, modelName);
        const aEmb = await ragEngine.generateEmbedding(aiReply, baseUrl, apiKey, modelName);
        await dbTransaction(req.dek, (freshDb) => {
          const freshUser = freshDb.users.find(u => u.id === userId);
          if (!freshUser) return;
          // Update last 2 messages (user + assistant) with real embeddings
          const hist = freshUser.chatHistory || [];
          if (hist.length >= 2) {
            hist[hist.length - 2].embedding = uEmb;
            hist[hist.length - 1].embedding = aEmb;
          }
        });
      } catch(e) {
        // Silent: failed embeddings don't compromise chat
      }
    });

    // RAG BACKGROUND COMPRESSION
    // If we have at least 10 messages, trigger async compression
    if (chatLength >= 10 && chatLength % 10 === 0) {
        compressUserMemory(user.id, apiKey, baseUrl, modelName, req.dek, provider);
    }

    scheduleAnalyticsRecalculation(req.dek);

  } catch (error) {
    if (error.message && error.message.includes('timeout')) {
         console.error("Timeout during LLM API request.");
         res.status(500).json({ error: 'The coach is temporarily unavailable due to a timeout.' });
    } else {
         console.error("LLM API error:", error.message || error);
         res.status(500).json({ error: 'The coach is temporarily unavailable due to an LLM communication error.' });
    }
  }
}));

app.post('/api/users/:id/progress', asyncHandler(async (req, res) => {
    const { id } = req.params;
    const { weight, bodyFat, adherence } = req.body;

    const todayDate = new Date();
    const today = localCalendarDate(todayDate);
    // La settimana e' quella della data del check-in, non quella del giorno in
    // cui il server riceve la richiesta: un client puo' inviare una data ISO.
    const adherenceDate = adherence ? (normalizeIsoDate(adherence.date) || today) : today;
    const weekIdentifier = isoWeekKey(adherenceDate);

    await dbTransaction(req.dek, (db) => {
        const userIndex = db.users.findIndex(u => u.id === id);
        if (userIndex === -1) throw new HttpError(404, "User not found");

        const user = db.users[userIndex];
        if (!user.progressData || typeof user.progressData !== 'object') {
            throw new HttpError(400, "Progress data is not initialized for this user.");
        }
        if (!Array.isArray(user.progressData.adherenceHistory)) user.progressData.adherenceHistory = [];
        if (!Array.isArray(user.progressData.weightHistory)) user.progressData.weightHistory = [];
        if (!Array.isArray(user.progressData.performanceHistory)) user.progressData.performanceHistory = [];

        if (user.progressData.adherenceHistory.some(entry => entryWeekKey(entry) === weekIdentifier)) {
            throw new HttpError(403, "Check-in for this week already performed.");
        }

        // --- START CORRECT BLOCK: Initial Weight Saving ---
        // Numeric check, not truthiness: a recorded weight of 0 is valid data.
        const parsedWeight = parseFloat(weight);
        const hasWeight = weight !== undefined && weight !== null && weight !== '' && !Number.isNaN(parsedWeight);
        if (hasWeight) {
            // Check if it's the FIRST weight registration ever
            if (user.progressData.weightHistory.length === 0) {
                console.log(`[PROGRESS] First weight check-in for userId: ${id.slice(0,8)}. Initial weight: ${parsedWeight} kg.`);
                // Ensure benchmarkProfile exists
                if (!user.benchmarkProfile) {
                    user.benchmarkProfile = { initialWeight: 0, targetWeight: 0 };
                }
                user.benchmarkProfile.initialWeight = parsedWeight;
            }
            const parsedBodyFat = (bodyFat !== undefined && bodyFat !== null && bodyFat !== '')
                ? parseFloat(bodyFat)
                : null;
            user.progressData.weightHistory.push({
                date: today,
                weight: parsedWeight,
                bodyFat: Number.isNaN(parsedBodyFat) ? null : parsedBodyFat
            });
        }
        // --- END CORRECT BLOCK ---

        if (adherence) {
            // La settimana ISO non basta: senza il giorno reale il roster mostra
            // "check-in N giorni fa" sbagliato e ordina per il lunedi' ISO.
            // Il server salva la data del check-in; una data ISO valida fornita
            // dal client vince, altrimenti si usa la data reale del giorno.
            user.progressData.adherenceHistory.push({
                week: weekIdentifier,
                ...adherence,
                date: adherenceDate
            });
        }

        analyticsEngine.calculateRiskFactors(user);
        db.users[userIndex] = user;
    });

    scheduleAnalyticsRecalculation(req.dek);

    res.json({ message: "Progress saved, analytics updated and initial weight confirmed!" });
}));

app.get('/api/analytics/dashboard', asyncHandler(async (req, res) => {
    const db = await readDb(req.dek);
    if (!db.analytics || !db.analytics.globalMetrics) {
        return res.status(500).json({ error: "Analytics data not yet calculated." });
    }

    // Calculate at-risk clients (existing logic)
    const atRiskClients = db.users.filter(u => u.riskFactors && u.riskFactors.riskLevel === 'high')
        .sort((a, b) => (a.riskFactors.adherenceScore || 0) - (b.riskFactors.adherenceScore || 0));

    // --- NEW LOGIC: Identify clients with missing check-in for current week ---
    const currentWeekIdentifier = isoWeekKey(localCalendarDate(new Date()));

    const clientsMissingCheckin = db.users.filter(user => {
        // If there's no adherence data, check-in is definitely missing
        if (!user.progressData || !user.progressData.adherenceHistory || user.progressData.adherenceHistory.length === 0) {
            return true;
        }
        // Check if there's an entry for the current ISO week (date first).
        const hasCheckedInThisWeek = user.progressData.adherenceHistory.some(
            entry => entryWeekKey(entry) === currentWeekIdentifier
        );
        // Return true (add to list) if they HAVEN'T done check-in
        return !hasCheckedInThisWeek;
    });
    // --- END NEW LOGIC ---

    // Calculate risk distribution (existing logic)
    const riskDistribution = [0, 0, 0]; // low, medium, high
    db.users.forEach(u => {
        if (u.riskFactors) {
            if (u.riskFactors.riskLevel === 'low') riskDistribution[0]++;
            else if (u.riskFactors.riskLevel === 'medium') riskDistribution[1]++;
            else if (u.riskFactors.riskLevel === 'high') riskDistribution[2]++;
        }
    });

    // Calculate adherence trend (existing logic)
    const adherenceTrend = { labels: [], data: [] };
    const allAdherenceEntries = db.users.flatMap(u => 
        (u.progressData && u.progressData.adherenceHistory) ? u.progressData.adherenceHistory : []
    );

    for (let i = 25; i >= 0; i--) {
        const targetDate = new Date();
        targetDate.setDate(targetDate.getDate() - (i * 7));

        const weekIdentifier = isoWeekKey(localCalendarDate(targetDate));
        const weekNum = isoWeekFromDate(localCalendarDate(targetDate)).week;

        const label = `W${weekNum}`;
        adherenceTrend.labels.push(label);

        const entriesThisWeek = allAdherenceEntries.filter(entry => entryWeekKey(entry) === weekIdentifier);
        
        let totalAdherenceRatio = 0;
        if (entriesThisWeek.length > 0) {
            const sumOfRatios = entriesThisWeek.reduce((sum, entry) => {
                if (entry.workouts_planned > 0) {
                    return sum + (entry.workouts_completed / entry.workouts_planned);
                }
                return sum;
            }, 0);
            totalAdherenceRatio = sumOfRatios / entriesThisWeek.length;
        }
        
        adherenceTrend.data.push(totalAdherenceRatio);
    }
    
    // Aggiungi la nuova lista alla risposta JSON
    res.json({
        globalMetrics: db.analytics.globalMetrics,
        atRiskClients,
        clientsMissingCheckin, // <-- NUOVO DATO INVIATO AL FRONTEND
        chartData: {
            riskDistribution,
            adherenceTrend
        }
    });
}));

// Central async error handler: a database read/decrypt/parse failure or a
// failed atomic write becomes a 5xx JSON response. Never continue with empty
// defaults, never report a write that did not happen.
app.use((err, req, res, next) => {
    console.error('[API ERROR]', err && err.message ? err.message : err);
    if (res.headersSent) return next(err);
    const status = (err && (err.status || err.statusCode)) || 500;
    const expose = Boolean(err && err.expose);
    res.status(status).json({
        error: status >= 500
            ? (expose ? err.message : 'Internal server error')
            : (err.message || 'Request failed')
    });
});
// ====================================================================================

wss.on('connection', ws => {
  ws.lastSeen = Date.now();
  console.log(`[WS] Client connected (${wss.clients.size} total).`);
  resetShutdownTimer();

  ws.on('message', message => {
    resetShutdownTimer(); // Reset also on client activity
    try {
      const data = JSON.parse(message);
      if (data.type === 'heartbeat_ack') {
        ws.lastSeen = Date.now();
      }
    } catch(e) {}
  });

  ws.on('close', () => {
    console.log(`[WS] Client disconnected. Remaining: ${wss.clients.size}`);
    if (wss.clients.size === 0) {
      startShutdownTimer();
    }
  });

  ws.on('error', error => { console.error('WebSocket error:', error); });
});

// Manual heartbeat every 10 seconds (sent from server)
const heartbeatInterval = setInterval(() => {
  const now = Date.now();
  wss.clients.forEach(ws => {
    // If client hasn't responded for more than 30 seconds, terminate
    if (now - ws.lastSeen > 30000) {
      console.log('[HEARTBEAT] Client timeout (>30s), terminating connection.');
      return ws.terminate();
    }
    // Send heartbeat signal
    if (ws.readyState === 1) { // WebSocket.OPEN
        ws.send(JSON.stringify({ type: 'heartbeat' }));
    }
  });
}, 10000);

function shutdown() {
  console.log('[SHUTDOWN IGNORED] Server will remain active to allow client reconnection.');
  // We don't close the server and don't execute process.exit(0).
  // This prevents closing during navigation on static pages like settings.html.
}

wss.on('close', shutdown);

// Accounts exist -> the database must exist and look encrypted. Anything else
// is a known-bad installation: report it explicitly and leave the file alone.
function validateStartupDatabase() {
  startupDbError = null;
  if (!auth.hasUsers()) return;

  let rawData;
  try {
    rawData = fs.readFileSync(dbPath, 'utf8');
  } catch (error) {
    startupDbError = `database.json is missing or unreadable at ${dbPath} while user accounts exist ` +
      `(${error.message}). Restore the file from a backup before using the app.`;
    console.error('[DB] FATAL:', startupDbError);
    return;
  }

  let parsed;
  try {
    parsed = JSON.parse(rawData);
  } catch (error) {
    startupDbError = `database.json is not valid JSON at ${dbPath} while user accounts exist ` +
      `(${error.message}). The file was left untouched: restore it from a backup before using the app.`;
    console.error('[DB] FATAL:', startupDbError);
    return;
  }

  if (!parsed || !parsed.iv || !parsed.data || !parsed.authTag) {
    startupDbError = `database.json is not encrypted at ${dbPath} while user accounts exist ` +
      '(interrupted first run or replaced file). The file was left untouched: restore it from a backup before using the app.';
    console.error('[DB] FATAL:', startupDbError);
  }
}

// Single-instance lock in the data directory. The write queues and the temp
// file logic are per-process: a second server on the same folder would lose
// updates and cross-rename temp files. The second instance exits immediately.
let instanceLockHeld = false;

const LOCK_STALE_MS = 24 * 60 * 60 * 1000; // a lock this old is never trusted
const LOCK_UNREADABLE_GRACE_MS = 600;      // wait for a concurrent writer
const LOCK_UNREADABLE_STALE_MS = 60 * 1000; // empty/garbage older than this is stale

function sleepSync(milliseconds) {
  Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, milliseconds);
}

function fsyncDirectorySync(directory) {
  if (IS_WINDOWS) return;
  try {
    const fd = fs.openSync(directory, 'r');
    try { fs.fsyncSync(fd); } finally { fs.closeSync(fd); }
  } catch (error) {
    // Directory fsync unsupported on some filesystems.
  }
}

function lockAgeMs() {
  try {
    return Date.now() - fs.statSync(lockPath).mtimeMs;
  } catch (error) {
    return 0;
  }
}

function readLockOwner() {
  try {
    const raw = fs.readFileSync(lockPath, 'utf8');
    if (!raw.trim()) return { state: 'empty' };
    const parsed = JSON.parse(raw);
    if (!parsed || !Number.isInteger(parsed.pid) || parsed.pid <= 0) return { state: 'invalid' };
    return { state: 'ok', pid: parsed.pid };
  } catch (error) {
    if (error.code === 'ENOENT') return { state: 'missing' };
    return { state: 'unreadable' };
  }
}

function pidIsAlive(pid) {
  try {
    process.kill(pid, 0);
    return true;
  } catch (error) {
    return error.code === 'EPERM'; // exists but owned by another user
  }
}

// On Linux, a live pid may have been reused by an unrelated process. The
// command line is the best-effort proof that it is still our server. Without
// /proc (or on another OS) liveness alone is trusted.
function pidLooksLikeServer(pid) {
  if (process.platform !== 'linux') return true;
  try {
    const cmdline = fs.readFileSync(`/proc/${pid}/cmdline`)
      .toString('utf8')
      .replace(/\0/g, ' ')
      .trim()
      .toLowerCase();
    if (!cmdline) return false;
    const execName = path.basename(process.execPath).toLowerCase();
    if (execName === 'node' || execName === 'node.exe') {
      return cmdline.includes('server.js');
    }
    return cmdline.includes('server.js') || cmdline.includes(execName);
  } catch (error) {
    return true; // /proc/<pid> not readable: trust the liveness check
  }
}

// Atomic acquisition: the JSON is fully written and fsynced in a private temp
// file, then hard-linked to lockPath. link() fails with EEXIST when another
// process won, so no reader can ever observe an empty/partial lock.
function tryCreateInstanceLock() {
  const tmpPath = path.join(
    baseDir,
    `${path.basename(lockPath)}.${process.pid}.${crypto.randomBytes(6).toString('hex')}.tmp`
  );
  try {
    const fd = fs.openSync(tmpPath, 'wx', 0o600);
    try {
      fs.writeFileSync(fd, JSON.stringify({ pid: process.pid, startedAt: new Date().toISOString() }), 'utf8');
      fs.fsyncSync(fd);
    } finally {
      fs.closeSync(fd);
    }
    try {
      fs.linkSync(tmpPath, lockPath);
    } finally {
      try { fs.unlinkSync(tmpPath); } catch (cleanupError) { /* already linked */ }
    }
    fsyncDirectorySync(baseDir);
    instanceLockHeld = true;
    return true;
  } catch (error) {
    try { fs.unlinkSync(tmpPath); } catch (cleanupError) { /* never created */ }
    if (error.code === 'EEXIST') return false;
    throw error;
  }
}

function acquireInstanceLock() {
  for (let attempt = 0; attempt < 20; attempt++) {
    let created;
    try {
      created = tryCreateInstanceLock();
    } catch (error) {
      console.error(`[LOCK] Cannot create the instance lock at ${lockPath}: ${error.message}`);
      return false;
    }
    if (created) return true;

    const owner = readLockOwner();
    if (owner.state === 'missing') continue;

    if (owner.state !== 'ok') {
      // Empty/garbage lock: either a process is still acquiring (give it a
      // short grace period) or a crash left it behind. Never steal a fresh one.
      if (lockAgeMs() < LOCK_UNREADABLE_STALE_MS) {
        if (attempt * 100 < LOCK_UNREADABLE_GRACE_MS) {
          sleepSync(100);
          continue;
        }
        console.error(
          `\n[LOCK] ${lockPath} is empty or unreadable and newer than ` +
          `${LOCK_UNREADABLE_STALE_MS / 1000}s. If no other instance is running, ` +
          `delete it and start again.\n`
        );
        return false;
      }
    } else {
      const age = lockAgeMs();
      if (age >= LOCK_STALE_MS) {
        console.warn(`[LOCK] Removing stale lock older than 24h (pid ${owner.pid}).`);
      } else if (!pidIsAlive(owner.pid)) {
        console.warn(`[LOCK] Removing stale lock: pid ${owner.pid} is not running.`);
      } else if (!pidLooksLikeServer(owner.pid)) {
        console.warn(`[LOCK] Removing stale lock: pid ${owner.pid} is not a MetaOpenCoach server.`);
      } else {
        console.error(
          `\n[LOCK] Another MetaOpenCoach instance is already running in this folder ` +
          `(pid ${owner.pid}). Stop it before starting a second one. If it crashed, ` +
          `delete ${lockPath} and start again.\n`
        );
        return false;
      }
    }

    try {
      fs.unlinkSync(lockPath);
    } catch (error) {
      if (error.code !== 'ENOENT') {
        console.error(`[LOCK] Cannot remove stale lock ${lockPath}: ${error.message}`);
        return false;
      }
    }
  }
  console.error(`[LOCK] Could not acquire the instance lock at ${lockPath}. If no other instance is running, delete the file and retry.`);
  return false;
}

function releaseInstanceLock() {
  if (!instanceLockHeld) return;
  instanceLockHeld = false;
  let ownerPid;
  try {
    ownerPid = JSON.parse(fs.readFileSync(lockPath, 'utf8')).pid;
  } catch (error) {
    return; // unreadable/absent: never delete a file we cannot attribute to us
  }
  if (ownerPid !== process.pid) return; // another process owns it now
  try { fs.unlinkSync(lockPath); } catch (error) { /* already gone */ }
}

process.on('exit', releaseInstanceLock);
process.once('SIGINT', () => { releaseInstanceLock(); process.exit(0); });
process.once('SIGTERM', () => { releaseInstanceLock(); process.exit(0); });

function startServer(portToTry) {
  server.listen(portToTry, async () => {
    await initDb();
    validateStartupDatabase();
    port = portToTry; // Update global variable with actual port
    console.log(`\n🚀 MetaOpenCoach_Base listening on http://localhost:${port}`);
    console.log(`📁 Database:       ${dbPath}`);
    console.log(`📦 Packaged (pkg): ${!!process.pkg}`);
    console.warn(`\n[SECURITY] If you expose the app on network (not on localhost), you MUST implement an HTTPS proxy to protect the Bearer Token in transit from MITM attacks.\n`);

    openBrowser(port);

    startShutdownTimer(STARTUP_GRACE_PERIOD);
  });

  server.on('error', (e) => {
    if (e.code === 'EADDRINUSE') {
      console.log(`Port ${portToTry} busy, trying ${portToTry + 1}...`);
      startServer(portToTry + 1);
    } else {
      console.error("Server error:", e);
    }
  });
}

// Exported for integration tests. Normal runs still bind a port; tests set
// METAOPENCOACH_NO_LISTEN=1 and require this module directly.
module.exports = { readDb, readDbFirstRun, writeDb, safeWriteDb, dbTransaction };

if (process.env.METAOPENCOACH_NO_LISTEN !== '1') {
  // Refuse a second process on the same data directory before it can touch the
  // database. The first instance keeps running and answering.
  if (!acquireInstanceLock()) {
    process.exit(1);
  }
  startServer(port);
}