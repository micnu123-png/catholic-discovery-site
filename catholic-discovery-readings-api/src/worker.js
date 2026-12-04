
const CALENDAR_API = "https://cpbjr.github.io/catholic-readings-api";
const BIBLE_API = "https://rest.api.bible/v1";
const OPENAI_API = "https://api.openai.com/v1/responses";
const GOOGLE_TTS_API =
  "https://texttospeech.googleapis.com/v1/text:synthesize";

const BOOKS = {
  genesis: "GEN", exodus: "EXO", leviticus: "LEV",
  numbers: "NUM", deuteronomy: "DEU", joshua: "JOS",
  judges: "JDG", ruth: "RUT", "1 samuel": "1SA",
  "2 samuel": "2SA", "1 kings": "1KI", "2 kings": "2KI",
  "1 chronicles": "1CH", "2 chronicles": "2CH",
  ezra: "EZR", nehemiah: "NEH", tobit: "TOB",
  judith: "JDT", esther: "EST", "1 maccabees": "1MA",
  "2 maccabees": "2MA", job: "JOB", psalm: "PSA",
  psalms: "PSA", proverbs: "PRO", ecclesiastes: "ECC",
  "song of songs": "SNG", wisdom: "WIS", sirach: "SIR",
  isaiah: "ISA", jeremiah: "JER", lamentations: "LAM",
  baruch: "BAR", ezekiel: "EZK", daniel: "DAN",
  hosea: "HOS", joel: "JOL", amos: "AMO", obadiah: "OBA",
  jonah: "JON", micah: "MIC", nahum: "NAM",
  habakkuk: "HAB", zephaniah: "ZEP", haggai: "HAG",
  zechariah: "ZEC", malachi: "MAL", matthew: "MAT",
  mark: "MRK", luke: "LUK", john: "JHN", acts: "ACT",
  romans: "ROM", "1 corinthians": "1CO",
  "2 corinthians": "2CO", galatians: "GAL",
  ephesians: "EPH", philippians: "PHP", colossians: "COL",
  "1 thessalonians": "1TH", "2 thessalonians": "2TH",
  "1 timothy": "1TI", "2 timothy": "2TI", titus: "TIT",
  philemon: "PHM", hebrews: "HEB", james: "JAS",
  "1 peter": "1PE", "2 peter": "2PE", "1 john": "1JN",
  "2 john": "2JN", "3 john": "3JN", jude: "JUD",
  revelation: "REV"
};

const ALLOWED_ORIGINS = new Set([
  "https://catholic-discovery-site.micnu123.workers.dev",
  "http://localhost:8787",
  "http://127.0.0.1:8787"
]);

function json(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8" }
  });
}

function addCors(response, origin) {
  const headers = new Headers(response.headers);
  if (ALLOWED_ORIGINS.has(origin)) {
    headers.set("Access-Control-Allow-Origin", origin);
    headers.set("Vary", "Origin");
  }
  headers.set("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
  headers.set("Access-Control-Allow-Headers", "Content-Type");
  return new Response(response.body, {
    status: response.status,
    headers
  });
}

function validDate(value) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value || "")) return false;
  const date = new Date(`${value}T12:00:00Z`);
  return !Number.isNaN(date.getTime()) &&
    date.toISOString().slice(0, 10) === value;
}

async function fetchJson(url, options = {}) {
  const response = await fetch(url, options);
  const raw = await response.text();
  let data;
  try {
    data = JSON.parse(raw);
  } catch {
    data = { message: raw.slice(0, 300) };
  }
  if (!response.ok) {
    throw new Error(
      data?.message || data?.error?.message ||
      `External service returned HTTP ${response.status}`
    );
  }
  return data;
}

async function getLiturgy(date) {
  const [year, month, day] = date.split("-");
  const mmdd = `${month}-${day}`;

  const results = await Promise.allSettled([
    fetchJson(`${CALENDAR_API}/readings/${year}/${mmdd}.json`),
    fetchJson(`${CALENDAR_API}/liturgical-calendar/${year}/${mmdd}.json`)
  ]);

  const readings =
    results[0].status === "fulfilled" ? results[0].value : null;
  const calendar =
    results[1].status === "fulfilled" ? results[1].value : null;

  if (!readings && !calendar) {
    throw new Error(
      `No liturgical data was found for ${date}. ` +
      "The calendar source may not cover that date yet."
    );
  }

  return {
    date,
    season: readings?.season || calendar?.season || null,
    celebration: calendar?.celebration || null,
    readings: readings?.readings || null,
    usccbLink: readings?.usccbLink || null,
    available: {
      readings: Boolean(readings?.readings),
      calendar: Boolean(calendar)
    }
  };
}

async function bibleRequest(path, env) {
  if (!env.API_BIBLE_KEY) {
    throw new Error("The API.Bible key is not configured.");
  }
  return fetchJson(`${BIBLE_API}${path}`, {
    headers: {
      "api-key": env.API_BIBLE_KEY,
      "Accept": "application/json"
    }
  });
}

function parseReference(reference) {
  // Supports simple references such as Luke 14:25-33.
  // Complex multi-range references need additional parsing.
  const match = String(reference || "").trim().match(
    /^(.+?)\s+(\d+):\s*(\d+)[a-z]?(?:\s*-\s*(\d+)[a-z]?)?/i
  );
  if (!match) return null;

  const bookName = match[1].toLowerCase().trim();
  const bookId = BOOKS[bookName];
  const chapter = Number(match[2]);
  const start = Number(match[3]);
  const end = Number(match[4] || match[3]);

  if (!bookId || !chapter || !start || end < start ||
      end - start > 100) return null;

  return { bookId, chapter, start, end };
}

async function getPassage(reference, env) {
  if (!env.BIBLE_ID) {
    return {
      reference,
      text: null,
      warning: "Set BIBLE_ID to a translation your account can access."
    };
  }

  const p = parseReference(reference);
  if (!p) {
    return {
      reference,
      text: null,
      warning: "Unsupported or complex Scripture reference."
    };
  }

  const first = `${p.bookId}.${p.chapter}.${p.start}`;
  const last = `${p.bookId}.${p.chapter}.${p.end}`;
  const passageId = first === last ? first : `${first}-${last}`;

  try {
    const result = await bibleRequest(
      `/bibles/${encodeURIComponent(env.BIBLE_ID)}` +
      `/passages/${encodeURIComponent(passageId)}` +
      "?content-type=text&include-notes=false&include-titles=true",
      env
    );

    return {
      reference,
      text: result.data?.content || null,
      copyright: result.data?.copyright || null
    };
  } catch (error) {
    return { reference, text: null, warning: error.message };
  }
}

async function getReadings(date, env) {
  const liturgy = await getLiturgy(date);
  const references = Object.entries(liturgy.readings || {})
    .filter(([, value]) => typeof value === "string" && value.trim());

  const scripture = await Promise.all(
    references.map(async ([key, reference]) => ({
      key,
      ...await getPassage(reference, env)
    }))
  );

  return {
    ...liturgy,
    scripture,
    warnings: scripture
      .filter(item => !item.text)
      .map(item => `${item.reference}: ${item.warning}`)
  };
}

async function makeReflection(date, env) {
  if (!env.OPENAI_API_KEY) {
    throw new Error("The OpenAI API key is not configured.");
  }

  const readings = await getReadings(date, env);
  const available = readings.scripture.filter(item => item.text);

  if (!available.length) {
    return json({
      error: "Bible text is unavailable. Check your translation ID, " +
        "account permissions, and Scripture references.",
      readings
    }, 422);
  }

  const scripture = available.map(item =>
    `${item.reference}\n${item.text}`
  ).join("\n\n");

  const prompt = `
Prepare a Catholic daily reflection for ${date}.

Celebration: ${readings.celebration?.name || "Not supplied"}
Liturgical season: ${readings.season || "Not supplied"}

Use only these retrieved Scripture passages as the basis:
${scripture}

Provide:
1. A clear title.
2. A thoughtful Catholic reflection of about 450 words.
3. Three practical applications.
4. A short closing prayer.

Be faithful to the provided passages. Do not invent quotations,
readings, saints' biographies, or liturgical facts. Avoid copying
long passages of Scripture. Label the result as an AI-assisted
reflection, not an official Church text or a priest-approved homily.
`;

  const response = await fetch(OPENAI_API, {
    method: "POST",
    headers: {
      "Authorization": `Bearer ${env.OPENAI_API_KEY}`,
      "Content-Type": "application/json"
    },
    body: JSON.stringify({
      model: env.OPENAI_MODEL || "gpt-4.1-mini",
      input: [
        {
          role: "system",
          content: "You are a careful Catholic study assistant. " +
            "Be accurate, respectful, and transparent."
        },
        { role: "user", content: prompt }
      ],
      max_output_tokens: 1500
    })
  });

  const result = await response.json();
  if (!response.ok) {
    throw new Error(result?.error?.message || "OpenAI request failed.");
  }

  const reflection = result.output_text ||
    (result.output || [])
      .flatMap(item => item.content || [])
      .filter(item => item.type === "output_text")
      .map(item => item.text).join("\n");

  if (!reflection) throw new Error("No reflection was returned.");

  return json({
    date,
    label: "AI-assisted reflection — review before publication",
    reflection,
    celebration: readings.celebration,
    season: readings.season,
    readings: readings.readings,
    usccbLink: readings.usccbLink,
    warnings: readings.warnings
  });
}

async function makeMp3(body, env) {
  if (!env.GOOGLE_TTS_API_KEY) {
    throw new Error("The Google Cloud TTS key is not configured.");
  }

  const text = String(body.text || "").trim();
  if (!text) return json({ error: "Text is required." }, 400);
  if (text.length > 4500) {
    return json({
      error: "Text is too long for one request. Shorten it to 4,500 characters."
    }, 413);
  }

  const response = await fetch(
    `${GOOGLE_TTS_API}?key=${encodeURIComponent(env.GOOGLE_TTS_API_KEY)}`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        input: { text },
        voice: {
          languageCode: body.languageCode || "en-GB",
          name: body.voiceName || "en-GB-Standard-A"
        },
        audioConfig: {
          audioEncoding: "MP3",
          speakingRate: Math.min(1.25, Math.max(0.75,
            Number(body.speakingRate || 1))),
          pitch: Math.min(6, Math.max(-6, Number(body.pitch || 0)))
        }
      })
    }
  );

  const result = await response.json();
  if (!response.ok) {
    throw new Error(
      result?.error?.message || "Google Text-to-Speech failed."
    );
  }
  if (!result.audioContent) {
    throw new Error("No audio was returned.");
  }

  const binary = atob(result.audioContent);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) {
    bytes[i] = binary.charCodeAt(i);
  }

  const date = validDate(body.date)
    ? body.date
    : new Date().toISOString().slice(0, 10);

  return new Response(bytes, {
    headers: {
      "Content-Type": "audio/mpeg",
      "Content-Disposition":
        `attachment; filename="catholic-discovery-${date}.mp3"`,
      "Cache-Control": "no-store"
    }
  });
}

export default {
  async fetch(request, env) {
    const origin = request.headers.get("Origin") || "";

    if (request.method === "OPTIONS") {
      return addCors(new Response(null, { status: 204 }), origin);
    }

    const url = new URL(request.url);

    try {
      let response;

      if (request.method === "GET" && url.pathname === "/api/health") {
        response = json({
          ok: true,
          service: "Catholic Discovery Readings API"
        });
      } else if (request.method === "GET" &&
                 url.pathname === "/api/bibles") {
        const data = await bibleRequest("/bibles", env);
        response = json({
          bibles: (data.data || []).map(bible => ({
            id: bible.id,
            name: bible.name,
            abbreviation: bible.abbreviation,
            language: bible.language,
            copyright: bible.copyright
          }))
        });
      } else if (request.method === "GET" &&
                 url.pathname === "/api/readings") {
        const date = url.searchParams.get("date");
        if (!validDate(date)) {
          response = json({
            error: "Use a valid date in YYYY-MM-DD format."
          }, 400);
        } else {
          response = json(await getReadings(date, env));
        }
      } else if (request.method === "POST" &&
                 url.pathname === "/api/reflection") {
        const body = await request.json();
        if (!validDate(body.date)) {
          response = json({ error: "A valid date is required." }, 400);
        } else {
          response = await makeReflection(body.date, env);
        }
      } else if (request.method === "POST" &&
                 url.pathname === "/api/audio") {
        response = await makeMp3(await request.json(), env);
      } else {
        response = json({
          error: "Route not found.",
          routes: [
            "GET /api/health",
            "GET /api/bibles",
            "GET /api/readings?date=YYYY-MM-DD",
            "POST /api/reflection",
            "POST /api/audio"
          ]
        }, 404);
      }

      return addCors(response, origin);
    } catch (error) {
      return addCors(json({
        error: error.message || "Unexpected server error."
      }, 502), origin);
    }
  }
};
