# Competitor Radar Chrome extension

The extension adds the current website to Competitor Radar and gives you a quick view of unread, high-impact changes. It is a Manifest V3 extension with no build step.

## Load the extension

1. Start the Competitor Radar backend at `http://localhost:8000`.
2. In Chrome, open `chrome://extensions`.
3. Turn on **Developer mode**.
4. Choose **Load unpacked** and select this `extension` folder.
5. Pin Competitor Radar from the Extensions menu, then open its settings.

## Configure

Set the backend URL (default `http://localhost:8000`), optional API key, and dashboard URL (default `http://localhost:5173`), then select **Save & test connection**. A remote backend must use HTTPS. The extension requests permission only for that backend origin. The test reports whether the backend connected, the API key was rejected, or the backend could not be reached.

## Use the popup

Open a competitor's website and click the Competitor Radar toolbar icon. The popup fills in the page URL and suggests a name from `og:site_name`, the page title, or the hostname. Add an optional CSS selector yourself, or choose **Pick element** and click the content to monitor; press Esc to cancel. Choose whether to scrape immediately, then add the competitor. If the exact URL is already monitored, the popup links to its dashboard page instead.

The lower part of the popup lists up to three recent unread changes with impact 7 or higher. Use **Mark all read** to clear unread items or **Open dashboard** to review them in the full app.

## Toolbar badge

- The badge shows the unread count; counts above 99 are shown as `99+`.
- Red means at least one unread change has impact 7 or higher.
- The dashboard accent colour means unread changes exist, but none have impact 7 or higher.
- A grey `!` means the backend could not be reached.
- An empty badge means there are no unread changes.

## Run tests

The extension's only npm dependency is used by its tests. From this folder, install it and run the Node test suite:

```sh
npm install
npm test
```

## Troubleshooting

- **Backend isn't reachable:** start the backend, check the configured backend URL, and verify that it is listening on port 8000.
- **Wrong API key:** update the optional key in the extension settings. It must match `API_KEY` in the backend environment.
- **CORS error:** reload the extension and restart the backend. The backend permits Chrome extension origins; if you use a custom backend build, ensure its CORS middleware allows the `chrome-extension://` origin and the `X-API-Key` header.
- **Remote backend permission:** save the remote HTTPS URL from the extension settings page and grant the requested origin permission.
- **Picker unavailable:** open a regular HTTP or HTTPS page. Chrome internal pages and other restricted pages do not allow content scripts.
