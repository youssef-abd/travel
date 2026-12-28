#!/usr/bin/env bash
# copy the page + logos + PWA files into web/public, then deploy to Cloudflare Pages (project travelsearch). Run from anywhere.
set -e
cd "$(dirname "$0")"
mkdir -p public/logos
cp ../app/index.html public/index.html
cp ../app/logos/*.png public/logos/
cp ../app/pwa/* public/
cp ../app/map.json public/map.json
cp ../app/routes.json public/routes.json
# hotels page (https://.../hotels/): page, styles, helpers and seller logos
mkdir -p public/hotels/logos
cp ../hotels/app/index.html ../hotels/app/hotels.css ../hotels/app/core.js ../hotels/app/hotels.js public/hotels/
cp ../hotels/app/logos/*.png public/hotels/logos/
mkdir -p public/hotels/vendor
cp ../hotels/app/vendor/* public/hotels/vendor/
npx --yes wrangler pages deploy public --project-name travelsearch --branch main --commit-dirty=true
