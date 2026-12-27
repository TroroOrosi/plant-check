# Project notes

## Commands
- Run the tests with `npm test -- --runInBand`; the database fixture cannot be shared between workers.
- Use `pnpm`, not `npm`, to add packages.
- Never commit `.env` or anything under `secrets/`.

## Style
- Write commit messages in the imperative mood.
- Keep functions short and give variables clear names.
- API errors are returned as `{"error": {"code", "message"}}`, never as a bare string.

## History
- The March migration of the billing table took 14 minutes on staging.
- On 11/2 we tried `esbuild` 0.19 and went back because of source maps.
