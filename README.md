# talk-sync

A slideshow you drive from your phone while everyone else follows on theirs. One presenter, any number of viewers, no sign-in, no app, no dependencies beyond Python 3.

- **Audience** opens `/talk/` (hand out the link or a QR code). Their phone or the room screen shows the slide you are on and changes when you change it.
- **Presenter** opens `/talk/present?key=YOUR_KEY` once. Swipe left or right, or use the buttons. Your speaker notes, the next slide's title and a running clock sit under the slide. Sideways, the slide sits left and the notes right.
- **Slides** are one JSON file. Six slide kinds: title, big statement, bullet list, cards, big-number stats, close.

The server is 150 lines of Python standard library: it keeps the current slide number, pushes changes to viewers over Server-Sent Events, and falls back to polling if a phone's network drops the stream.

## Run it

```bash
git clone <this repo> && cd talk-sync
python3 -c "import secrets; open('presenter.key','w').write(secrets.token_urlsafe(12))"
TALK_PORT=8095 python3 server.py
# audience:  http://localhost:8095/talk/
# presenter: http://localhost:8095/talk/present?key=$(cat presenter.key)
```

Copy `example-slides.json` to `slides.json`, edit it, restart. Without a `slides.json` the example deck runs. Your deck stays out of git (`slides.json` is ignored) so you can publish the code without publishing the talk.

## Put it on the internet

Run it behind any HTTPS reverse proxy. The one thing the proxy must do is not buffer the event stream. nginx:

```nginx
location /talk/ {
    proxy_pass http://127.0.0.1:8095;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_buffering off;
    proxy_cache off;
    proxy_read_timeout 1h;
}
location = /talk { return 301 /talk/; }
```

A systemd unit is in `talk-sync.service` (edit the paths and user). Make the QR code with `python3 -c "import qrcode; qrcode.make('https://your.site/talk/').save('qr.png')"` (needs `pip install qrcode`).

## How it works

- `GET /talk/` and `GET /talk/present` serve the same `page.html` in viewer or presenter mode with the deck inlined.
- `GET /talk/events` is an SSE stream; every viewer holds one open. `GET /talk/state` is the polling fallback.
- `POST /talk/set {"slide": n}` needs the presenter key (cookie set by the first `?key=` visit, or an `X-Key` header).
- The current slide is written to `state.json` so a restart does not lose your place.

Everything a viewer sees is escaped before it reaches the DOM; the deck JSON is the only trusted input. There is no audience interaction on purpose: it is a remote control, not a quiz app.

## License

MIT.
