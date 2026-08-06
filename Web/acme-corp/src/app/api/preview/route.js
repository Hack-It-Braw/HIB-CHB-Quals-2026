export async function POST(request) {
  const { url } = await request.json();

  const response = await fetch(url);

  const body = await response.text();

  return Response.json({
    body,
  });
}
