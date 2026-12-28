{
 "site": "pinefold.example",
 "reached": true,
 "name": "Pinefold",
 "checks": [
  {
   "key": "structured_data",
   "ok": false,
   "detail": "no JSON-LD on the home page says which company runs it"
  },
  {
   "key": "profiles",
   "ok": false,
   "detail": "links no other profiles (sameAs); the HTML a bot gets links none either: add your GitHub, LinkedIn or the like"
  },
  {
   "key": "one_name",
   "ok": false,
   "detail": "several names: \"Pinefold: invoicing for small studios\" (page title), \"Pinefold\" (marmalade.toml). Pick one and use it in each place"
  },
  {
   "key": "description",
   "ok": false,
   "detail": "no meta description or structured description"
  }
 ],
 "profiles": [],
 "same_name": [],
 "draft": "<script type=\"application/ld+json\">\n{\n  \"@context\": \"https://schema.org\",\n  \"@type\": \"Organization\",\n  \"name\": \"Pinefold\",\n  \"url\": \"https://pinefold.example/\"\n}\n</script>"
}
