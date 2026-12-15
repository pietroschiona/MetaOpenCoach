const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const dbCrypto = require('./db-crypto');

const isPkg = typeof process.pkg !== 'undefined';
const baseDir = isPkg ? path.dirname(process.execPath) : process.cwd();

const authPath = path.join(baseDir, 'auth.json');
const sessionsPath = path.join(baseDir, 'sessions.json');

// Secrets at rest must not be world-readable. chmod is a no-op on Windows,
// where the OS ACL model applies instead.
function restrictPermissions(filePath) {
    if (process.platform === 'win32') return;
    try {
        fs.chmodSync(filePath, 0o600);
    } catch (e) {
        // Best effort: a refused chmod must not break login/registration.
    }
}

// sessions.json must be useless on its own: a stolen copy must not yield the
// session token nor the database key. Records are keyed by sha256(token) and
// the DEK is wrapped with AES-256-GCM under a key derived from the same token.
const SESSION_VERSION = 2;

function hashToken(token) {
    return crypto.createHash('sha256').update(token, 'utf8').digest();
}

function sessionKey(token) {
    return hashToken(token).toString('hex');
}

function wrapDEK(dek, token) {
    const iv = crypto.randomBytes(12);
    const cipher = crypto.createCipheriv(dbCrypto.ALGORITHM, hashToken(token), iv);
    let data = cipher.update(dek, null, 'hex');
    data += cipher.final('hex');
    return {
        keyIv: iv.toString('hex'),
        keyData: data,
        keyTag: cipher.getAuthTag().toString('hex')
    };
}

// Throws when the record was not wrapped with this token (wrong token, corrupt
// ciphertext, bad tag). The caller must treat that as an invalid session.
function unwrapDEK(record, token) {
    const decipher = crypto.createDecipheriv(
        dbCrypto.ALGORITHM,
        hashToken(token),
        Buffer.from(record.keyIv, 'hex')
    );
    decipher.setAuthTag(Buffer.from(record.keyTag, 'hex'));
    let data = decipher.update(record.keyData, 'hex', 'hex');
    data += decipher.final('hex');
    return Buffer.from(data, 'hex');
}

function serializeSessions(sessions) {
    const out = {};
    for (const hash of Object.keys(sessions)) {
        const session = sessions[hash];
        out[hash] = {
            username: session.username,
            expiresAt: session.expiresAt,
            v: SESSION_VERSION,
            keyIv: session.keyIv,
            keyData: session.keyData,
            keyTag: session.keyTag
        };
    }
    return out;
}

// Atomic synchronous writer: temp file in the same directory -> fsync -> rename.
// A crash mid-write can never truncate the previous auth/sessions file: the
// rename is the only step that replaces the final path. mode 0600 from creation.
function atomicWriteFileSync(filePath, contents) {
    const directory = path.dirname(filePath);
    const tmpPath = path.join(
        directory,
        `.${path.basename(filePath)}.${process.pid}.${crypto.randomBytes(6).toString('hex')}.tmp`
    );
    let fd = null;
    try {
        fd = fs.openSync(tmpPath, 'wx', 0o600);
        fs.writeFileSync(fd, contents, 'utf8');
        fs.fsyncSync(fd);
        fs.closeSync(fd);
        fd = null;
        fs.renameSync(tmpPath, filePath);
        restrictPermissions(filePath);
    } catch (error) {
        if (fd !== null) {
            try { fs.closeSync(fd); } catch (closeError) { /* already unusable */ }
        }
        try { fs.unlinkSync(tmpPath); } catch (cleanupError) { /* never created */ }
        throw error;
    }
}

function writeSessionsFile(sessions) {
    try {
        atomicWriteFileSync(sessionsPath, JSON.stringify(serializeSessions(sessions), null, 2));
    } catch (e) {
        console.error("Error saving sessions:", e);
    }
}

function baseRecord(value) {
    if (!value || typeof value !== 'object' || Array.isArray(value)) return null;
    if (typeof value.expiresAt !== 'number' || !Number.isFinite(value.expiresAt)) return null;
    return {
        username: typeof value.username === 'string' ? value.username : null,
        expiresAt: value.expiresAt
    };
}

function loadSessions() {
    if (!fs.existsSync(sessionsPath)) return {};
    try {
        restrictPermissions(sessionsPath);
        const data = JSON.parse(fs.readFileSync(sessionsPath, 'utf8'));
        if (!data || typeof data !== 'object' || Array.isArray(data)) {
            throw new Error('sessions.json is not a JSON object');
        }

        const sessions = {};
        let changed = false;
        for (const key of Object.keys(data)) {
            const value = data[key];
            const base = baseRecord(value);
            if (!base) {
                changed = true; // malformed record: drop it, never trust it
                continue;
            }
            if (/^[0-9a-f]{64}$/.test(key) && value.keyIv && value.keyData && value.keyTag) {
                // Current format: key = sha256(token), DEK wrapped by token.
                sessions[key] = {
                    username: base.username,
                    expiresAt: base.expiresAt,
                    keyIv: String(value.keyIv),
                    keyData: String(value.keyData),
                    keyTag: String(value.keyTag),
                    dek: null
                };
            } else if (
                typeof value.dek === 'string' &&
                /^[0-9a-fA-F]{64}$/.test(value.dek) &&
                /^[0-9a-fA-F]{64}$/.test(key)
            ) {
                // Legacy format: key = token in chiaro, DEK in esadecimale.
                // The token is right here, so re-wrap immediately and drop the
                // plaintext key from the rewritten file.
                sessions[sessionKey(key)] = {
                    username: base.username,
                    expiresAt: base.expiresAt,
                    ...wrapDEK(Buffer.from(value.dek, 'hex'), key),
                    dek: null
                };
                changed = true;
            } else {
                changed = true; // unknown or incomplete record: drop it
            }
        }

        if (changed) {
            writeSessionsFile(sessions);
        }
        return sessions;
    } catch (e) {
        // A corrupt file is not "no sessions": callers get 401. It is left on
        // disk rather than silently replaced.
        console.error("Error loading sessions:", e);
        return {};
    }
}

function saveSessions() {
    writeSessionsFile(activeSessions);
}

function readAuthFile() {
    if (fs.existsSync(authPath)) {
        restrictPermissions(authPath);
        return JSON.parse(fs.readFileSync(authPath, 'utf8'));
    }
    return { users: {} };
}

function writeAuthFile(data) {
    // Atomic: a crash must never leave auth.json truncated (it holds the wrapped
    // DEKs; losing it makes the encrypted database undecryptable).
    atomicWriteFileSync(authPath, JSON.stringify(data, null, 2));
}

// Generate a random DEK (Data Encryption Key) to be wrapped by KEK (Key Encryption Key)
function generateDEK() {
    return crypto.randomBytes(32); // 256 bits
}

// FIX VUL-002: registerUser is now async because deriveKeyFromPassword returns a Promise.
async function registerUser(username, password, dekToWrap) {
    const authData = readAuthFile();
    if (authData.users[username]) {
        throw new Error('Username already exists');
    }
    if (dekToWrap && !Buffer.isBuffer(dekToWrap)) {
        throw new Error('Invalid DEK');
    }

    const salt = crypto.randomBytes(16).toString('hex');
    const kek = await dbCrypto.deriveKeyFromPassword(password, salt); // Key Encryption Key
    // Share the existing database key with the new account, or create a new one
    // only when this is the first registration.
    const dek = dekToWrap || generateDEK(); // Data Encryption Key

    // Encrypt DEK with KEK
    const iv = crypto.randomBytes(16);
    const cipher = crypto.createCipheriv(dbCrypto.ALGORITHM, kek, iv);
    let wrappedDEK = cipher.update(dek, null, 'hex');
    wrappedDEK += cipher.final('hex');
    const authTag = cipher.getAuthTag().toString('hex');

    authData.users[username] = {
        salt,
        iv: iv.toString('hex'),
        wrappedDEK,
        authTag
    };

    writeAuthFile(authData);

    return { username, sessionToken: generateSessionToken(username, dek), dek };
}

// FIX VUL-002: verifyUser is now async to await deriveKeyFromPassword.
async function verifyUser(username, password) {
    const authData = readAuthFile();
    const userRecord = authData.users[username];
    if (!userRecord) {
        throw new Error('Invalid username or password');
    }

    const kek = await dbCrypto.deriveKeyFromPassword(password, userRecord.salt);

    // Decrypt DEK
    try {
        const decipher = crypto.createDecipheriv(dbCrypto.ALGORITHM, kek, Buffer.from(userRecord.iv, 'hex'));
        decipher.setAuthTag(Buffer.from(userRecord.authTag, 'hex'));
        let dekStr = decipher.update(userRecord.wrappedDEK, 'hex', 'hex');
        dekStr += decipher.final('hex');
        const dek = Buffer.from(dekStr, 'hex');

        return { username, sessionToken: generateSessionToken(username, dek), dek };
    } catch (e) {
        throw new Error('Invalid username or password');
    }
}

// In-memory sessions (persisted to sessions.json)
const activeSessions = loadSessions();

function generateSessionToken(username, dek) {
    const token = crypto.randomBytes(32).toString('hex');
    activeSessions[sessionKey(token)] = {
        username,
        dek,
        expiresAt: Date.now() + 24 * 60 * 60 * 1000, // 24h
        ...wrapDEK(dek, token)
    };
    saveSessions();
    return token;
}

function getSessionDEK(token) {
    if (!token) {
        return null;
    }
    const hash = sessionKey(token);
    const session = activeSessions[hash];
    if (!session) {
        return null;
    }
    if (Date.now() > session.expiresAt) {
        delete activeSessions[hash];
        saveSessions();
        return null;
    }
    if (!session.dek) {
        // Loaded from disk: decrypt with the presented token. A record that
        // cannot be decrypted is invalid, never a reason to fall back to a
        // plaintext DEK. Crash, do not limp: drop it and fail the request.
        try {
            session.dek = unwrapDEK(session, token);
        } catch (e) {
            console.error("Invalid session record removed:", e.message);
            delete activeSessions[hash];
            saveSessions();
            return null;
        }
    }
    // Auto-extend session
    session.expiresAt = Date.now() + 24 * 60 * 60 * 1000;
    saveSessions();
    return session.dek;
}

function hasUsers() {
    const authData = readAuthFile();
    return Object.keys(authData.users).length > 0;
}

function logout(token) {
    if (!token) {
        return;
    }
    const hash = sessionKey(token);
    if (activeSessions[hash]) {
        delete activeSessions[hash];
        saveSessions();
    }
}

module.exports = {
    registerUser,
    verifyUser,
    getSessionDEK,
    hasUsers,
    logout,
    generateDEK
};
