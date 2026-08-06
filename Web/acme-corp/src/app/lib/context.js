export function buildContext(request) {
  return {
    request: {
      pathname: request.nextUrl.pathname,
      method: request.method,
    },

    headers: {
      userAgent: request.headers.get("user-agent"),
      referer: request.headers.get("referer"),
      authorization: request.headers.get("authorization"),
      requestId: request.headers.get("x-request-id") ?? crypto.randomUUID(),
    },

    isApi: request.nextUrl.pathname.startsWith("/api"),

    isAdmin: request.nextUrl.pathname.startsWith("/admin"),
  };
}
