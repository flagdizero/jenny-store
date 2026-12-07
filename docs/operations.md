# La bottega su hps

> **Di passaggio.** Dal 07/12/2026 la vetrina sta nel repo (`site/`) e la serve GitHub Pages
> ([github.md](github.md)). Jenny la legge da `flagdizero.github.io/jenny-store`. Questo server
> resta finché i telefoni di prova di prima, che leggono ancora `jenny-store.flagdizero.com`,
> non hanno la build nuova; poi si spegne, e questa pagina va via con `server/`.

## Primo avvio

1. `git clone` del repo su hps (da Gitea), poi `cd jenny-store`.
2. `.env` da `.env.example`:
   - `STORE_ACCEPTED_KEYS=main-2026,spare-2026` (**mai** `test` in produzione);
   - `STORE_ADMIN_ADDR=` l'indirizzo Tailscale di hps (`tailscale ip -4`).
3. Il segreto in `server/secrets/` (cartella `700`, file `600`), 48 caratteri casuali:
   ```bash
   mkdir -p server/secrets && chmod 700 server/secrets
   python3 -c "import secrets;print(secrets.token_urlsafe(48))" > server/secrets/admin_token
   chmod 600 server/secrets/*
   ```
   `admin_token` serve alla CLI sul Mac (`BOTTEGA_ADMIN_TOKEN`). Ogni pezzo è gratis
   (dal 07/12/2026): non c'è più una chiave del proprietario.
4. `docker compose up -d --build`.
5. Nel Cloudflare Tunnel già su hps: Public Hostname `jenny-store.flagdizero.com` →
   `http://localhost:8200`. La porta 8201 non va nel tunnel.
6. Regola di cache su Cloudflare per `jenny-store.flagdizero.com/v1/index.json*`: rispettare
   gli header dell'origine (`max-age=300`). I pacchetti sono `immutable` e possono restare in cache.

## Pubblicare (dal Mac)

```bash
python -m tools.bottega check
python -m tools.bottega sign --key main-2026        # chiede la passphrase
BOTTEGA_ADMIN_TOKEN=… python -m tools.bottega publish --url http://<tailscale di hps>:8201
curl -s "https://jenny-store.flagdizero.com/v1/index.json?v=$(date +%s)" | head -c 200
```

Il `?v=` serve a scavalcare la cache di Cloudflare per controllare: guardare l'header non basta.

## Aggiornare il server

`git pull && docker compose up -d --build`. Il volume `data` resta.

## Se si perde il volume

La fonte vera è il repo (`catalog/`, `state/`) più la chiave: `sign` non serve, basta
`publish` dell'ultimo `dist/` firmato (o rifirmare con un `serial` più alto). I contatori si perdono.

## Se si perde o si teme rubata la chiave principale

Si firma con la riserva (`spare-2026`), che l'APK conosce già. La release successiva di Jenny
porta una riserva nuova.
