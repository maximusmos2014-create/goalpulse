// GoalPulse: створення платежу LiqPay для VIP-підписки.
// Секрети (задаються в Supabase, не в коді): LIQPAY_PUBLIC_KEY, LIQPAY_PRIVATE_KEY.
import { createClient } from "npm:@supabase/supabase-js@2";

const PRICES: Record<number, { name: string; amount: number }> = {
  1: { name: "Basic", amount: 229 },
  2: { name: "Pro", amount: 459 },
  3: { name: "Ultra", amount: 919 },
};

const cors = {
  "Access-Control-Allow-Origin": "https://www.goalpulse.com.ua",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { ...cors, "Content-Type": "application/json" },
  });

const utf8ToB64 = (s: string) => {
  const bytes = new TextEncoder().encode(s);
  let bin = "";
  bytes.forEach((b) => (bin += String.fromCharCode(b)));
  return btoa(bin);
};

// Підпис LiqPay: base64(sha1(private_key + data + private_key))
export async function liqpaySign(privateKey: string, data: string): Promise<string> {
  const digest = await crypto.subtle.digest(
    "SHA-1",
    new TextEncoder().encode(privateKey + data + privateKey),
  );
  let bin = "";
  new Uint8Array(digest).forEach((b) => (bin += String.fromCharCode(b)));
  return btoa(bin);
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { headers: cors });
  if (req.method !== "POST") return json({ error: "Метод не підтримується" }, 405);

  const pub = Deno.env.get("LIQPAY_PUBLIC_KEY");
  const priv = Deno.env.get("LIQPAY_PRIVATE_KEY");
  if (!pub || !priv) return json({ error: "Оплата тимчасово недоступна" }, 503);

  const url = Deno.env.get("SUPABASE_URL")!;
  const anon = Deno.env.get("SUPABASE_ANON_KEY")!;
  const service = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;

  // Хто платить — визначаємо з токена входу, а не з тіла запиту.
  const authHeader = req.headers.get("Authorization") ?? "";
  const userClient = createClient(url, anon, { global: { headers: { Authorization: authHeader } } });
  const { data: userData } = await userClient.auth.getUser();
  const user = userData?.user;
  if (!user) return json({ error: "Спочатку увійдіть в акаунт" }, 401);

  const body = await req.json().catch(() => ({}));
  const planNo = Number(body?.plan);
  const plan = PRICES[planNo];
  if (!plan) return json({ error: "Невірний тариф" }, 400);

  const orderId = `gp_${user.id.slice(0, 8)}_${plan.name.toLowerCase()}_${Date.now()}`;
  const params = {
    version: 3,
    public_key: pub,
    action: "pay",
    amount: plan.amount,
    currency: "UAH",
    description: `GoalPulse VIP ${plan.name} (1 місяць)`,
    order_id: orderId,
    language: "uk",
    result_url: "https://www.goalpulse.com.ua/?vip=1",
    server_url: `${url}/functions/v1/liqpay-callback`,
  };
  const data = utf8ToB64(JSON.stringify(params));
  const signature = await liqpaySign(priv, data);

  const admin = createClient(url, service);
  const { error } = await admin.from("payments").insert({
    order_id: orderId,
    user_id: user.id,
    plan: planNo,
    amount: plan.amount,
    status: "created",
  });
  if (error) return json({ error: "Не вдалося створити платіж" }, 500);

  return json({ data, signature });
});
