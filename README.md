# talk-sync

**Drive a slideshow from your phone. Everyone else follows on theirs.**

![A phone showing the presenter view with notes next to a big screen showing the same slide](docs/hero.png)

No projector fights, no "can everyone see this", no app to install. You open one page on your phone and swipe; the audience opens one link (hand out a QR code) and their phones, or the room screen, show the slide you are on, the moment you change it.

- **Presenter view**: the slide, your speaker notes, the next slide's title and a running clock. Swipe or tap. Hold the phone sideways and the notes move beside the slide.
- **Audience view**: just the slide. No controls, no sign-in, nothing to tap.
- **One JSON file is the deck.** Six slide kinds: title, big statement, list, cards, big numbers, close.
- **Nothing to install.** 150 lines of Python standard library. Server-Sent Events push the slide; polling catches any phone whose network drops the stream.
- **Survives you.** The current slide is kept on disk, so a restart does not lose your place.

| Presenter, portrait | Presenter, sideways |
| --- | --- |
| ![Presenter portrait](docs/presenter-portrait.png) | ![Presenter landscape](docs/presenter-landscape.png) |

| Audience phone | Audience screen |
| --- | --- |
| ![Audience phone](docs/audience-phone.png) | ![Audience screen](docs/audience-screen.png) |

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
