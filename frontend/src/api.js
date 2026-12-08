export async function request(path, body, signal) {
  let response;
  try {
    response = await fetch(`/api/${path}`, {
      method: body === undefined ? 'GET' : 'POST',
      headers: body === undefined ? {} : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
      cache: 'no-store', signal: signal ?? AbortSignal.timeout(30000),
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new Error('Cannot reach the model API. The free server may be waking up; please retry shortly.');
  }
  let data;
  try { data = await response.json(); }
  catch { throw new Error('The model API returned an unreadable response. Please retry shortly.'); }
  if (!response.ok) throw new Error(data.message || 'The request could not be completed. Check your inputs and try again.');
  return data;
}
