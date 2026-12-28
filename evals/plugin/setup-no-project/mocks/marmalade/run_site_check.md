{
 "bots": {
  "ok": true,
  "detail": "a request that says it is GPTBot, OAI-SearchBot, ClaudeBot or PerplexityBot gets the page"
 },
 "robots": {
  "ok": false,
  "detail": "blocks OAI-SearchBot"
 },
 "llms_txt": {
  "ok": false,
  "detail": "not found"
 },
 "sitemap": {
  "ok": false,
  "detail": "not found"
 },
 "renders": {
  "ok": true,
  "detail": "137 words readable without JavaScript"
 },
 "schema": {
  "ok": false,
  "detail": "no structured data on the home page"
 },
 "thin": {
  "ok": null,
  "detail": "could not check: no sitemap to pick pages from"
 },
 "signals": {
  "ok": true,
  "detail": "nothing asks AI to stay out of answers"
 },
 "snippets": {
  "ok": true,
  "detail": "no limit on quoting in the 1 page read"
 },
 "indexable": {
  "ok": true,
  "detail": "the 1 page read can be indexed"
 },
 "identity": {
  "ok": false,
  "detail": "no JSON-LD on the home page says which company runs it"
 },
 "profiles": {
  "ok": false,
  "detail": "links no other profiles (sameAs); the HTML a bot gets links none either: add your GitHub, LinkedIn or the like"
 },
 "one_name": {
  "ok": true,
  "detail": "\"Pinefold: invoicing for small studios\" throughout; it reads like a headline, so check it is the name you go by"
 },
 "description": {
  "ok": false,
  "detail": "no meta description or structured description"
 },
 "llms_full": {
  "ok": false,
  "detail": "not found"
 },
 "twins": {
  "ok": false,
  "detail": "no Markdown twin answers for pinefold.example"
 },
 "readiness": {
  "score": 30,
  "passed": 6,
  "failed": 9,
  "skipped": 1,
  "checks": 15,
  "capped_by": "robots",
  "fix": {
   "robots": "marmalade robots pinefold.example",
   "llms_txt": "marmalade llms-txt pinefold.example",
   "schema": "marmalade identity pinefold.example",
   "identity": "marmalade identity pinefold.example",
   "profiles": "marmalade identity pinefold.example",
   "description": "marmalade identity pinefold.example",
   "llms_full": "marmalade twins pinefold.example --full",
   "twins": "marmalade twins pinefold.example"
  },
  "kit": "marmalade audit pinefold.example --kit DIR"
 },
 "benchmark": {
  "compared_score": 30,
  "higher_than": 0,
  "sites": 645,
  "made": "2026-12-27",
  "source": "Sites named by the Active and Public companies in Y Combinator's public company directory.",
  "pass_share": {
   "robots": 98,
   "llms_txt": 49,
   "sitemap": 80,
   "schema": 65,
   "identity": 63,
   "profiles": 36,
   "description": 92,
   "llms_full": 15,
   "twins": 6
  }
 },
 "saved": false,
 "saved_note": "Nothing was saved: this is not the site of a project in this folder."
}
