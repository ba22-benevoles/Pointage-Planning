// Supabase Edge Function « kuma-status »
// Interroge la page de statut publique d'Uptime Kuma et renvoie un résumé
// compact (un objet par sonde) au bandeau de supervision du pointage.
//
// Secrets à définir (supabase secrets set ...) :
//   KUMA_URL         ex. https://status.geronimo22.ynh.fr
//   KUMA_SLUG        slug de la page de statut Kuma, ex. ba22
//   ALLOWED_ORIGINS  origines autorisées, séparées par des virgules
//                    ex. https://pointage.esl22.fr,http://localhost:8888

const KUMA_URL = (Deno.env.get("KUMA_URL") ?? "https://status.geronimo22.ynh.fr").replace(/\/$/, "");
const KUMA_SLUG = Deno.env.get("KUMA_SLUG") ?? "ba22";
const ALLOWED = (Deno.env.get("ALLOWED_ORIGINS") ?? "https://pointage.esl22.fr")
  .split(",").map((s) => s.trim()).filter(Boolean);

function corsHeaders(origin: string): Record<string, string> {
  return {
    "Access-Control-Allow-Origin": ALLOWED.includes(origin) ? origin : ALLOWED[0],
    "Access-Control-Allow-Headers": "authorization, apikey, content-type, x-client-info",
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Vary": "Origin",
  };
}

// Kuma renvoie des dates UTC « 2026-11-19 20:15:03.123 » sans fuseau.
function toIso(t: unknown): string | null {
  if (!t) return null;
  const s = String(t);
  const iso = /[zZ]|[+-]\d\d:?\d\d$/.test(s) ? s : s.replace(" ", "T") + "Z";
  const d = new Date(iso);
  return isNaN(d.getTime()) ? null : d.toISOString();
}

// Intervalle « habituel » d'une sonde, en secondes : médiane des écarts entre
// mesures successives (Kuma ne le publie pas sur la page de statut).
// La médiane ignore les mesures rapprochées des nouvelles tentatives après un échec.
function intervalleSec(beats: Array<{ time?: unknown }>): number | null {
  const t = beats.map((b) => toIso(b.time)).filter(Boolean).map((s) => Date.parse(s as string));
  const ecarts: number[] = [];
  for (let i = 1; i < t.length; i++) if (t[i] > t[i - 1]) ecarts.push((t[i] - t[i - 1]) / 1000);
  if (!ecarts.length) return null;
  ecarts.sort((a, b) => a - b);
  return Math.round(ecarts[Math.floor(ecarts.length / 2)]);
}

Deno.serve(async (req) => {
  const headers = {
    ...corsHeaders(req.headers.get("origin") ?? ""),
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
  };
  if (req.method === "OPTIONS") return new Response("ok", { headers });

  const checkedAt = new Date().toISOString();
  try {
    const signal = AbortSignal.timeout(8000);
    const [pageRes, hbRes] = await Promise.all([
      fetch(`${KUMA_URL}/api/status-page/${KUMA_SLUG}`, { signal }),
      fetch(`${KUMA_URL}/api/status-page/heartbeat/${KUMA_SLUG}`, { signal }),
    ]);
    if (!pageRes.ok || !hbRes.ok) {
      throw new Error(`Kuma a répondu HTTP ${pageRes.status} / ${hbRes.status}`);
    }
    const page = await pageRes.json();
    const hb = await hbRes.json();

    const monitors = [];
    for (const group of page.publicGroupList ?? []) {
      for (const m of group.monitorList ?? []) {
        const beats = hb.heartbeatList?.[m.id] ?? hb.heartbeatList?.[String(m.id)] ?? [];
        const last = beats.length ? beats[beats.length - 1] : null;
        const up24 = hb.uptimeList?.[`${m.id}_24`];
        monitors.push({
          id: m.id,
          group: group.name,
          name: m.name,
          status: last ? last.status : null, // 0 down, 1 up, 2 pending, 3 maintenance
          msg: last?.msg ?? "",
          time: last ? toIso(last.time) : null,
          ping: last?.ping ?? null,
          uptime24: typeof up24 === "number" ? up24 : null,
          interval: intervalleSec(beats), // secondes, ou null si moins de 2 mesures
        });
      }
    }
    return new Response(JSON.stringify({ ok: true, checkedAt, monitors }), { headers });
  } catch (e) {
    // 200 volontaire : le bandeau distingue « Kuma injoignable » d'une panne de la fonction.
    return new Response(
      JSON.stringify({ ok: false, checkedAt, error: String((e as Error)?.message ?? e) }),
      { headers },
    );
  }
});
