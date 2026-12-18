// GoalPulse: приймає підтвердження оплати від LiqPay (server_url) і видає VIP-тариф.
// LiqPay надсилає POST з полями data і signature. Підпис перевіряємо обов'язково.
import { createClient } from "npm:@supabase/supabase-js@2";

const enc = new TextEncoder();

async function sign(privateKey: string, data: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-1", enc.encode(privateKey + data + privateKey));
  let bin = "";
  new Uint8Array(digest).forEach((b) => (bin += String.fromCharCode(b)));
  return btoa(bin);
}

function safeEqual(a: string, b: string): boolean {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

function b64ToUtf8(b64: string): string {
  const bin = atob(b64);
  const bytes = Uint8Array.from(bin, (c) => c.charCodeAt(0));
  return new TextDecoder().decode(bytes);
}

const DAY_MS = 24 * 60 * 60 * 1000;

Deno.serve(async (req) => {
  if (req.method !== "POST") return new Response("Method not allowed", { status: 405 });

  const priv = Deno.env.get("LIQPAY_PRIVATE_KEY");
  if (!priv) return new Response("Not configured", { status: 503 });

  const form = new URLSearchParams(await req.text());
  const data = form.get("data") ?? "";
  const signature = form.get("signature") ?? "";
  if (!data || !signature) return new Response("Bad request", { status: 400 });

  const expected = await sign(priv, data);
  if (!safeEqual(expected, signature)) return new Response("Bad signature", { status: 403 });

  let payment: Record<string, unknown>;
  try {
    payment = JSON.parse(b64ToUtf8(data));
  } catch {
    return new Response("Bad payload", { status: 400 });
  }

  const orderId = String(payment.order_id ?? "");
  const status = String(payment.status ?? "");
  const admin = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!);

  const { data: order } = await admin.from("payments").select("*").eq("order_id", orderId).maybeSingle();
  if (!order) return new Response("Unknown order", { status: 404 });

  await admin.from("payments").update({ status, raw: payment }).eq("order_id", orderId);

  // Тариф видаємо лише за успішною оплатою і точною сумою замовлення.
  const paidOk =
    status === "success" &&
    Number(payment.amount) === Number(order.amount) &&
    payment.currency === "UAH";
  if (paidOk) {
    const { data: current } = await admin
      .from("premium")
      .select("tier,expires_at")
      .eq("user_id", order.user_id)
      .maybeSingle();
    const active = !!current && new Date(current.expires_at).getTime() > Date.now();
    const base = active ? new Date(current!.expires_at).getTime() : Date.now();
    // Не понижуємо чинний тариф: покупка слабшого плану лише продовжує сильніший.
    const tier = active && current!.tier > order.plan ? current!.tier : order.plan;
    await admin.from("premium").upsert({
      user_id: order.user_id,
      tier,
      expires_at: new Date(base + 31 * DAY_MS).toISOString(),
      updated_at: new Date().toISOString(),
    });
  }

  return new Response("ok");
});
