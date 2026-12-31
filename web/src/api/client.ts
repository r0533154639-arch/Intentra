const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '';

export async function apiRequest<T>(path: string, options: RequestInit = {}): Promise<T> {
  const { headers, ...requestOptions } = options;
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...requestOptions,
      headers: {
        'Content-Type': 'application/json',
        ...headers,
      },
    });
  } catch {
    throw new Error('Unable to reach the server. Please try again.');
  }

  if (!response.ok) {
    const body = await response.text();
    if (response.status === 401) {
      window.dispatchEvent(new CustomEvent('intentra:unauthorized'));
    }
    let message = response.status >= 500
      ? 'The server could not complete the request. Please try again.'
      : 'Request could not be completed.';
    if (body) {
      try {
        const parsed: unknown = JSON.parse(body);
        if (parsed && typeof parsed === 'object' && 'detail' in parsed) {
          const detail = parsed.detail;
          if (typeof detail === 'string') {
            message = detail;
          } else if (Array.isArray(detail)) {
            const passwordError = detail.find((item) =>
              item &&
              typeof item === 'object' &&
              'loc' in item &&
              Array.isArray(item.loc) &&
              item.loc.includes('password')
            );
            if (passwordError) {
              message = 'Password must be at least 12 characters long.';
            } else {
              const firstMessage = detail.find((item) =>
                item &&
                typeof item === 'object' &&
                'msg' in item &&
                typeof item.msg === 'string'
              );
              if (firstMessage && typeof firstMessage.msg === 'string') {
                message = firstMessage.msg;
              }
            }
          }
        }
      } catch {
        message = 'Request could not be completed.';
      }
    }
    throw new Error(message);
  }

  return (await response.json()) as T;
}
