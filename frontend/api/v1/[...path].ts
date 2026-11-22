/**
 * Vercel serverless proxy: Mini App -> VPS API.
 *
 * Frontend so'rovlari same-origin `/api/v1/...` ga boradi, bu funksiya ularni
 * `API_BASE_URL` (masalan https://darsjadval.example.com/api/v1) ga o'tkazadi.
 * Shunda brauzerda CORS muammosi bo'lmaydi va domenni alohida qayta build
 * qilish shart emas — faqat Vercel env o'zgartiriladi.
 */

const upstream = process.env.API_BASE_URL?.replace(/\/+$/, '');

function json(body: unknown, status: number): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store' },
  });
}

export default async function proxy(request: Request): Promise<Response> {
  if (!upstream) {
    return json(
      {
        error: {
          code: 'API_NOT_CONFIGURED',
          message: 'API manzili sozlanmagan. Vercel loyihasida API_BASE_URL ni o\'rnating.',
        },
      },
      503,
    );
  }

  const url = new URL(request.url);
  const rest = url.pathname.replace(/^\/api\/v1\/?/, '');
  let target: URL;
  try {
    target = new URL(`${upstream}/${rest}${url.search}`);
  } catch {
    return json({ error: { code: 'BAD_API_URL', message: 'API_BASE_URL noto\'g\'ri.' } }, 500);
  }

  const headers = new Headers(request.headers);
  headers.delete('host');
  headers.delete('content-length');

  const hasBody = !['GET', 'HEAD'].includes(request.method.toUpperCase());
  try {
    const response = await fetch(target, {
      method: request.method,
      headers,
      body: hasBody ? await request.arrayBuffer() : undefined,
      redirect: 'manual',
    });

    const responseHeaders = new Headers();
    const contentType = response.headers.get('content-type');
    if (contentType) responseHeaders.set('content-type', contentType);
    responseHeaders.set('cache-control', 'no-store');

    return new Response(response.body, {
      status: response.status,
      headers: responseHeaders,
    });
  } catch (error) {
    return json(
      {
        error: {
          code: 'UPSTREAM_UNAVAILABLE',
          message: `API ga ulanib bo'lmadi: ${error instanceof Error ? error.message : 'noma\'lum xato'}`,
        },
      },
      502,
    );
  }
}
