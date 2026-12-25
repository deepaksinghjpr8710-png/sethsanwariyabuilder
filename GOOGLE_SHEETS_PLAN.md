# Google Sheets plan: SS Builders website

**Goal:** you edit one Google Sheet and the website updates. When a visitor sends an enquiry, it appears as a new row in the same sheet.

Status: plan only. Nothing here is connected to the site yet. The Excel option (`SS-Builders-Data.xlsx` with `update-site.sh`) is ready to use instead.

## How it works

```
Properties tab ─┐                          ┌─> Home, Properties, Property page
Settings tab  ──┼─> Apps Script (web app) ─┤
Enquiries tab <─┘                          └── Enquiry form sends to the script
```

- **Google Apps Script** is a small script attached to the sheet. It is free and needs no server.
- The sheet itself stays **private**. The script only gives out live properties and public contact details. Enquiries can be added through it but never read.
- Do not use "Publish to web" or "Anyone with the link" on this sheet, because it will hold customers' phone numbers.

## 1. The sheet

Create one spreadsheet with three tabs. Row 1 holds these exact headings.

**Properties** (one row per listing)

| Column | Example | Notes |
|---|---|---|
| id | `P001` | Unique. Never reuse or change it. |
| status | `Live` | Dropdown: Live, Sold, Hidden. Only Live is shown. |
| featured | `Yes` | Yes = also shown on the home page |
| title | Premium Plot, Malviya Nagar | |
| type | Plot | Dropdown: Plot, House, Villa, Apartment, Commercial |
| location | Malviya Nagar, Jaipur | |
| price | ₹1.25 Crore | Shown exactly as typed |
| size_gaj | 200 | Number |
| size_sqft | 1800 | Number |
| beds, baths | 3, 2 | Leave empty for plots |
| images | `P001-1.jpg, P001-2.jpg` | See "Photos" below |
| description | Wide road frontage... | |

**Settings** (two columns, `key` and `value`): `phone`, `whatsapp`, `email`, `address`, `hours`, `heroTitle`, `heroSubtitle`, `aboutTitle`, `aboutDesc`

**Enquiries** (filled by the website): `date`, `name`, `phone`, `property_id`, `message`, `page`, `status`. You update `status` yourself: New, Called, Visit booked, Closed.

**Photos:** a picture pasted into a Google Sheets cell cannot be used on the website. Google gives only a temporary link to it, which stops working after a short time. Put the photos in `images/properties/` on the website and type the file names in the sheet. Links to Google Drive photos can work, but Google does not officially support them for websites, and they have stopped working before.

## 2. The script

In the sheet: **Extensions > Apps Script**, then paste:

```js
const PUBLIC_SETTINGS = ['phone', 'whatsapp', 'email', 'address', 'hours',
  'heroTitle', 'heroSubtitle', 'aboutTitle', 'aboutDesc'];
const NOTIFY_EMAIL = ''; // address that should be told about new enquiries

function doGet() {
  const properties = rows('Properties')
    .filter(p => String(p.status).trim().toLowerCase() === 'live');
  const settings = {};
  rows('Settings').forEach(r => {
    if (PUBLIC_SETTINGS.includes(r.key)) settings[r.key] = r.value;
  });
  return json({ ok: true, properties, settings });
}

function doPost(e) {
  let d;
  try { d = JSON.parse(e.postData.contents); }
  catch (err) { return json({ ok: false, error: 'Bad request' }); }

  if (d.website) return json({ ok: true }); // hidden field: only bots fill it

  const name = clean(d.name, 80);
  const phone = String(d.phone || '').replace(/\D/g, '').slice(-10);
  if (!name) return json({ ok: false, error: 'Please enter your name.' });
  if (!/^[6-9]\d{9}$/.test(phone)) {
    return json({ ok: false, error: 'Please enter a 10-digit mobile number.' });
  }

  const lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try {
    sheet('Enquiries').appendRow([new Date(), name, phone,
      clean(d.property_id, 20), clean(d.message, 1000), clean(d.page, 200), 'New']);
  } finally {
    lock.releaseLock();
  }

  if (NOTIFY_EMAIL) {
    try {
      MailApp.sendEmail(NOTIFY_EMAIL, 'Website enquiry: ' + name,
        name + '\n' + phone + '\n' + clean(d.property_id, 20) + '\n\n' + clean(d.message, 1000));
    } catch (err) { console.error(err); } // the enquiry is already saved
  }
  return json({ ok: true });
}

function sheet(name) {
  return SpreadsheetApp.getActiveSpreadsheet().getSheetByName(name);
}

function rows(name) {
  const [head, ...body] = sheet(name).getDataRange().getValues();
  return body.filter(r => r[0] !== '')
    .map(r => Object.fromEntries(head.map((h, i) => [String(h).trim(), r[i]])));
}

// Trims, limits length, and stops text like "=IMPORTXML(...)" running as a formula
function clean(v, max) {
  const s = String(v == null ? '' : v).trim().slice(0, max);
  return /^[=+\-@]/.test(s) ? "'" + s : s;
}

function json(o) {
  return ContentService.createTextOutput(JSON.stringify(o))
    .setMimeType(ContentService.MimeType.JSON);
}
```

Then **Deploy > New deployment > Web app**, with *Execute as: Me* and *Who has access: Anyone*. Copy the URL ending in `/exec`.

After any later script change, use **Deploy > Manage deployments > Edit > New version**. That keeps the same URL. Changes to the sheet's rows need no deployment.

## 3. Website changes

| File | Change |
|---|---|
| `js/ss-site.js` | The one script that loads data for every page. Read properties and settings from the `/exec` URL. If it is slow or down, use the current JSON files. |
| `js/ss-home.js` | Show rows with `featured = Yes` first (the 3D model shows six) |
| Forms on `index.html`, `property-single.html` and `contact.html` | Add a mobile number box and save to the sheet, as well as opening WhatsApp |

Already done in the new design: every page reads the same listings, each property has its own page (`property-single.html?id=...`), and phone, email and address come from one place.

Sending an enquiry from the page:

```js
const res = await fetch(SHEET_URL, {
  method: 'POST',
  // text/plain on purpose: Apps Script cannot answer the browser's
  // permission check that application/json would trigger
  headers: { 'Content-Type': 'text/plain;charset=utf-8' },
  body: JSON.stringify({ name, phone, message, property_id, website, page: location.pathname })
});
const result = await res.json(); // show "sent" only if result.ok is true
```

If sending fails, keep what the visitor typed and offer the WhatsApp button.

**Speed:** Apps Script can take a few seconds to answer. The page should show the last saved copy at once, then update when the sheet replies.

## 4. Order of work

1. **Sheet:** create the tabs and copy in the six properties from `properties.json`.
2. **Reading:** deploy the script, then connect the home, properties and property pages.
   *Done when:* changing a price in the sheet changes it on the site after a refresh, and Hidden rows do not appear.
3. **Sending:** add the enquiry form.
   *Done when:* a test enquiry from a phone creates a row, a wrong number is refused, and an email arrives.
4. **Admin panel:** remove `/admin`, so there is only one place to edit. The GitHub access token it needs is then no longer required and can be revoked.

## 5. Limits to know about

- The script URL is visible to anyone who looks at the page code. The checks above stop simple bots, not a determined spammer. If spam starts, add Cloudflare Turnstile.
- Google limits daily script use and emails. This is fine for a normal property site. Check Google's current "Quotas for Google Services" page before running large ad campaigns.
- Collecting names and phone numbers needs a real Privacy Policy page. The footer link currently goes nowhere.

## 6. Needed from you

1. Which Google account should own the sheet?
2. Which email should receive new enquiries?
3. The real phone and WhatsApp numbers. `+91-141-234-5678` looks like a placeholder.
4. The correct office address. The Contact page says Raja Park and the footer says Mansarovar.
5. Real photos for each property.
