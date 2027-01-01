"""Builds the Emma Velott site into _site/.

Content lives in two files:
  books.json    one entry per book (title, prices, Gumroad link, blurb...)
  reviews.json  reader reviews, e.g.
                {"book": "a-fiery-widow-for-the-cold-duke",
                 "quote": "I couldn't put it down.",
                 "name": "Sarah", "source": "Instagram",
                 "url": "https://www.instagram.com/...", "stars": 5}
                ("url" and "stars" are optional)

To add a book, add it to books.json. Its cover, page, home-page card and
sitemap entry are all created automatically from that entry.

Run locally with SKIP_COVERS=1 to skip downloading covers.
"""
import datetime
import html
import json
import os
import re
import shutil
import subprocess

SITE = "https://emmavelott.com"
OUT = "_site"
TODAY = datetime.date.today().isoformat()
PRIORITY = 'fetchpriority="high" '
FONTS = "https://fonts.googleapis.com/css2?family=Lora:ital,wght@0,500;0,600;1,500&family=Open+Sans:ital,wght@0,400;0,500;0,600;1,400&display=swap"

BOOKS = json.load(open("books.json", encoding="utf-8"))
# First-chapter samples: {slug: {"heading": "...", "paras": ["...", ...]}}
SAMPLES = json.load(open("samples.json", encoding="utf-8")) if os.path.exists("samples.json") else {}
_ALL_REVIEWS = json.load(open("reviews.json", encoding="utf-8"))
REVIEWS = [r for r in _ALL_REVIEWS if "book" in r]
SET_REVIEWS = [r for r in _ALL_REVIEWS if "set" in r]  # reviews of a whole set, shown on that set's page
GOODREADS_BOOKS = {
    "a-jilted-bride-for-the-battle-scarred-duke": "267811735", "a-fiery-widow-for-the-cold-duke": "267811541",
    "the-rakish-viscounts-pretend-wife": "267811564", "twelve-days-to-teach-a-marquess": "267812004",
    "the-duke-hates-christmas": "271274716",
}
# Reading guides (trope/search landing pages): one entry per page, see build_guide()
GUIDES = json.load(open("guides.json", encoding="utf-8")) if os.path.exists("guides.json") else []
GUIDES_SLUG = "reading-guides"
SLUGS = {b["slug"] for b in BOOKS}
# The original catalogue (sold together as the Emma Velott Regency Collection) and the
# Hollybourne Christmas Novellas (sold together as their own bundle).
CORE = [b for b in BOOKS if not b.get("series")]
HOLLY = [b for b in BOOKS if b.get("series") == "hollybourne"]
HOLLY_SLUG = "hollybourne-christmas-novellas"
HOLLY_NAME = "The Hollybourne Christmas Novellas"
HOLLY_BUNDLE = "https://emmavelott.gumroad.com/l/hollybourne-christmas-novellas"
HOLLY_PRICE = 12.99
HOLLY_FULL = round(sum(float(x["price"]) for x in HOLLY), 2)
HOLLY_SAVE = int(100 * (1 - HOLLY_PRICE / HOLLY_FULL)) if HOLLY else 0
# The Whitlock Brothers: six linked Christmas novellas, sold singly and as their own six-book set.
WHIT = [b for b in BOOKS if b.get("series") == "whitlock"]
WHIT_SLUG = "whitlock-brothers-collection"
WHIT_NAME = "The Whitlock Brothers Collection"
BINGE_SLUG = "christmas-binge-read"  # landing page for the "Christmas video 1" Meta ad
WHIT_BUNDLE = "https://emmavelott.gumroad.com/l/whitlock-brothers-collection"
WHIT_PRICE = 21.49
WHIT_FULL = round(sum(float(x["price"]) for x in WHIT), 2)
WHIT_SAVE = int(100 * (1 - WHIT_PRICE / WHIT_FULL)) if WHIT else 0
# While a book has "preorder": true in books.json its buttons say "Pre-order" and
# the page says when it arrives. Remove the flag (or set it false) on release day.
HOLLY_PREORDER = any(b.get("preorder") for b in HOLLY)
RELEASE_NOTE = "Arrives 5 December 2026"
for r in REVIEWS:
    assert r.get("book") in SLUGS, f"review for unknown book: {r.get('book')}"


# ---------- Product structured data (Google merchant listings / free listings) ----------
# Gumroad permalinks double as SKUs. Books keep theirs in books.json ("sku").
BUNDLE_SLUG = "emma-velott-collection"
SET_SKU = {BUNDLE_SLUG: "EV-NMTHWD", "hollybourne-christmas-novellas": "EV-JLCELU", "complete-emma-velott-collection": "EV-RDESRC", "whitlock-brothers-collection": "EV-ROOZPL"}
FACEBOOK = "https://www.facebook.com/profile.php?id=61596411127455"
PINTEREST = "https://www.pinterest.com/emmavelott/"
GOODREADS = "https://www.goodreads.com/author/show/70828207.Emma_Velott"
AUTHOR = {"@type": "Person", "@id": SITE + "/#emma", "name": "Emma Velott", "url": SITE + "/",
          "sameAs": [GOODREADS, "https://www.instagram.com/emmavelott/", FACEBOOK, PINTEREST]}
_NO_DAYS = {"@type": "QuantitativeValue", "minValue": 0, "maxValue": 0, "unitCode": "DAY"}
# Ebooks are emailed instantly, so delivery is free with no handling or transit time.
DIGITAL_DELIVERY = {
    "@type": "OfferShippingDetails",
    "shippingRate": {"@type": "MonetaryAmount", "value": "0.00", "currency": "USD"},
    "shippingDestination": [{"@type": "DefinedRegion", "addressCountry": c} for c in ("US", "GB")],
    "deliveryTime": {"@type": "ShippingDeliveryTime", "handlingTime": _NO_DAYS, "transitTime": _NO_DAYS},
}


def product_node(url, name, desc, images, sku, price, buy, preorder=False, **extra):
    """One schema.org node typed as both Book and Product: Book makes author and
    bookFormat valid, Product makes the page count as a product in Search Console."""
    node = {
        "@type": ["Book", "Product"],
        "@id": url + "#product",
        "name": name,
        "url": url,
        "image": images,
        "description": desc,
        "sku": sku,
        "brand": {"@type": "Brand", "name": "Emma Velott"},
        "author": AUTHOR,
        "bookFormat": "https://schema.org/EBook",
        "inLanguage": "en",
        "genre": ["Regency romance", "Clean romance", "Historical romance"],
    }
    node.update(extra)
    node["offers"] = {
        "@type": "Offer",
        "url": buy,
        "price": f"{float(price):.2f}",
        "priceCurrency": "USD",
        "availability": "https://schema.org/" + ("PreOrder" if preorder else "InStock"),
        "itemCondition": "https://schema.org/NewCondition",
        "shippingDetails": DIGITAL_DELIVERY,
    }
    return node


def esc(s):
    return html.escape(s, quote=True)


def cover_alt(b):
    return f"Cover of {esc(b['title'])}, {esc(b['subtitle'].lower())} by Emma Velott"


def page_title(b):
    """Kept to about 65 characters so Google shows it in full."""
    t = f"{b['title']} | {'Christmas Regency Romance' if b.get('series') else 'Clean Regency Romance'}"
    return t if len(t) <= 65 else f"{b['title']} | Emma Velott"


# ---------- shared pieces ----------

# Shown under the buy buttons. Gumroad adds tax at checkout once the reader gives a ZIP code or country.
TAX_NOTE = "Tax may be added at checkout."

META_PIXEL_ID = "1181112837681717"
BUNDLE = "https://emmavelott.gumroad.com/l/emma-velott-collection"
BUNDLE_PRICE = 12.99
# Order of the fanned covers in the bundle feature and checkout offer (middle one is the big one).
BUNDLE_COVER_ORDER = ["the-rakish-viscounts-pretend-wife", "a-fiery-widow-for-the-cold-duke",
                      "a-jilted-bride-for-the-battle-scarred-duke"]
# All six books in one set (the Emma Velott Regency Collection plus the Hollybourne Christmas Novellas).
# Offered beside the three-book bundle in the checkout offer. Set ALL_BUNDLE to "" to switch it off.
ALL_BUNDLE = "https://emmavelott.gumroad.com/l/complete-emma-velott-collection"
ALL_NAME = "The Titled Gentlemen Collection"
ALL_SLUG = "complete-emma-velott-collection"
ALL_PRICE = 21.49
ALL_FULL = round(sum(float(x["price"]) for x in CORE + HOLLY), 2)
ALL_SAVE = int(100 * (1 - ALL_PRICE / ALL_FULL))

# Every book in one set: the six-book collection plus The Whitlock Brothers.
TWELVE = CORE + HOLLY + WHIT
TWELVE_SLUG = "emma-velott-twelve-book-collection"
TWELVE_NAME = "The Emma Velott Twelve-Book Collection"
TWELVE_BUNDLE = "https://emmavelott.gumroad.com/l/emma-velott-twelve-book-collection"
TWELVE_PRICE = 34.99
TWELVE_FULL = round(sum(float(x["price"]) for x in TWELVE), 2)
TWELVE_SAVE = int(100 * (1 - TWELVE_PRICE / TWELVE_FULL))
SET_SKU[TWELVE_SLUG] = "EV-AHYQQ"
# Book pages whose checkout offer is the twelve-book or six-book set (instead of six only).
OFFER_6_12 = {x["slug"] for x in CORE + HOLLY}
assert TWELVE_PRICE < 6 * min(float(x["price"]) for x in BOOKS), "twelve-book set no longer costs less than six singles: reword the 6-12 offer in bundle-upsell.js"
# Headline of the checkout offer. Only true while the set costs less than four single books.
assert ALL_PRICE < 4 * min(float(x["price"]) for x in BOOKS), "six-book set no longer costs less than four singles: reword ALL_SLOGAN"
ALL_SLOGAN = "Six books for <em>less than the price of four.</em>"
ALL_COVER_ORDER = ["twelve-days-to-keep-an-earl", "a-jilted-bride-for-the-battle-scarred-duke", "twelve-nights-to-trust-a-duke",
                   "a-fiery-widow-for-the-cold-duke", "twelve-days-to-teach-a-marquess", "the-rakish-viscounts-pretend-wife"]

GOOGLE_TAG_ID = "GTM-MC72GXTC"  # Google tag for GA4 property emmavelott.com (measurement ID G-BKEVHFKZTW)
GOOGLE_TAG = f"""<script async src="https://www.googletagmanager.com/gtag/js?id={GOOGLE_TAG_ID}"></script>
<script>
window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}
gtag('js',new Date());
</script>"""

# Meta Pixel: PageView on every page, Lead on reader-list signup, InitiateCheckout on any Gumroad buy link.
PIXEL = f"""<script>
!function(f,b,e,v,n,t,s){{if(f.fbq)return;n=f.fbq=function(){{n.callMethod?
n.callMethod.apply(n,arguments):n.queue.push(arguments)}};if(!f._fbq)f._fbq=n;
n.push=n;n.loaded=!0;n.version='2.0';n.queue=[];t=b.createElement(e);t.async=!0;
t.src=v;s=b.getElementsByTagName(e)[0];s.parentNode.insertBefore(t,s)}}(window,
document,'script','https://connect.facebook.net/en_US/fbevents.js');
fbq('init','{META_PIXEL_ID}');fbq('track','PageView');
document.addEventListener('submit',function(e){{var f=e.target;if(!(f.classList&&f.classList.contains('signup')))return;
fbq('track','Lead');if(window.gtag)gtag('event','generate_lead',{{method:'reader_list'}});
if(!f.dataset.thanks)return;var fr=document.getElementById('gr-sub');
if(!fr){{fr=document.createElement('iframe');fr.id=fr.name='gr-sub';fr.title='signup';fr.style.display='none';document.body.appendChild(fr);}}
f.target='gr-sub';var done=0,go=function(){{if(!done){{done=1;location.href=f.dataset.thanks;}}}};
fr.onload=go;setTimeout(go,6000);setTimeout(function(){{var b=f.querySelector('button');if(b)b.disabled=true;}},0);}});
</script>
<noscript><img height="1" width="1" style="display:none" alt="" src="https://www.facebook.com/tr?id={META_PIXEL_ID}&ev=PageView&noscript=1"></noscript>
{{TRACKING}}"""

# Which book each Gumroad link sells, keyed by its /l/ permalink.
# Used to put the book's ID on the InitiateCheckout event.
GUMROAD_PRODUCTS = {b["buy"].rstrip("/").rsplit("/l/", 1)[1]: {"id": b["slug"], "name": b["title"], "value": float(b["price"])} for b in BOOKS}
GUMROAD_PRODUCTS[BUNDLE.rsplit("/l/", 1)[1]] = {"id": "emma-velott-collection", "name": "The Emma Velott Regency Collection", "value": BUNDLE_PRICE}
if HOLLY:
    GUMROAD_PRODUCTS[HOLLY_BUNDLE.rsplit("/l/", 1)[1]] = {"id": HOLLY_SLUG, "name": HOLLY_NAME, "value": HOLLY_PRICE}
if ALL_BUNDLE and HOLLY:
    GUMROAD_PRODUCTS[ALL_BUNDLE.rsplit("/l/", 1)[1]] = {"id": ALL_SLUG, "name": ALL_NAME, "value": ALL_PRICE}
if WHIT:
    GUMROAD_PRODUCTS[WHIT_BUNDLE.rsplit("/l/", 1)[1]] = {"id": WHIT_SLUG, "name": WHIT_NAME, "value": WHIT_PRICE}

# Which product each page on this site shows, keyed by the page's path.
# Used for ViewContent (Meta) and view_item (GA4), with the same IDs as InitiateCheckout.
PAGE_PRODUCTS = {b["slug"]: {"id": b["slug"], "name": b["title"], "value": float(b["price"])} for b in BOOKS}
for _b in BOOKS:  # audiobook pages, at /<book>/audiobook/
    if _b.get("audiobook"):
        _a = _b["audiobook"]
        GUMROAD_PRODUCTS[_a["buy"].rsplit("/l/", 1)[1]] = PAGE_PRODUCTS[_b["slug"] + "/audiobook"] = {
            "id": _b["slug"] + "-audiobook", "name": _b["title"] + " (Audiobook)", "value": float(_a["price"])}
PAGE_PRODUCTS[BUNDLE_SLUG] = GUMROAD_PRODUCTS[BUNDLE.rsplit("/l/", 1)[1]]
if HOLLY:
    PAGE_PRODUCTS[HOLLY_SLUG] = GUMROAD_PRODUCTS[HOLLY_BUNDLE.rsplit("/l/", 1)[1]]
if ALL_BUNDLE and HOLLY:
    PAGE_PRODUCTS[ALL_SLUG] = GUMROAD_PRODUCTS[ALL_BUNDLE.rsplit("/l/", 1)[1]]
if WHIT:
    PAGE_PRODUCTS[WHIT_SLUG] = PAGE_PRODUCTS[BINGE_SLUG] = GUMROAD_PRODUCTS[WHIT_BUNDLE.rsplit("/l/", 1)[1]]

# Sale attribution.
# 1. When a visitor arrives with UTM tags (or a Meta/Bing/Pinterest click ID),
#    remember where they came from for 7 days, matching Meta's 7-day click window.
#    The latest ad click wins.
# 2. Every Gumroad link on the page gets those UTM tags added, plus
#    utm_term = the page the buy button was on, so each Gumroad sale shows
#    the ad/campaign that brought the reader and the page they bought from.
#    Gumroad ignores all the tags unless source, medium AND campaign are present,
#    so visitors who did not come from an ad get a campaign name too.
# 3. Buy links get wanted=true, which skips Gumroad's product page and opens
#    the payment form straight away (one less click before paying).
# 4. InitiateCheckout carries the book's ID, name and price.
#    Book and bundle pages also send ViewContent (Meta) and view_item (GA4) on load.
# 5. Buy links also carry ga_cid / ga_sid (the reader's GA4 visitor and visit IDs).
#    Gumroad Ping hands them to the gumroad-ga4 Cloudflare Worker, which records
#    the sale in GA4 as part of that same visit, so it is credited to the right ad.
# 6. Buy links do NOT carry Meta's click ID (fbclid) or fbc/fbp. Passing them
#    (1-2 Dec 2026) coincided with Gumroad dropping the UTMs from every ad sale,
#    so they were removed on 3 Dec 2026. Any fbclid saved by the old version is
#    cleared from the visitor's browser.
# 7. Clicks on a Kobo book link send kobo_click to GA4 with the book, the link and
#    the page. Kobo shares no sales data, so this counts visits to Kobo, never sales.
TRACKING = """<script>
(function(){
var P=__PRODUCTS__,K=['utm_source','utm_medium','utm_campaign','utm_content'],S='ev_utm',DAY=864e5,t=null;
try{t=JSON.parse(localStorage.getItem(S)||'null');if(t&&Date.now()-t.at>7*DAY)t=null;}catch(e){}
var q=new URLSearchParams(location.search),n=null;
if(K.some(function(k){return q.get(k);})){n={};K.forEach(function(k){if(q.get(k))n[k]=q.get(k).slice(0,100);});}
else if(q.get('fbclid')){n={utm_source:'facebook',utm_medium:'paid_social',utm_campaign:'untagged_meta_ad'};}
else if(q.get('msclkid')){n={utm_source:'bing',utm_medium:'cpc',utm_campaign:'untagged_bing_ad'};}
else if(q.get('epik')){n={utm_source:'pinterest',utm_medium:'paid_social',utm_campaign:'untagged_pinterest_ad'};}
else if(!t&&document.referrer){var r='';try{r=new URL(document.referrer).hostname.replace(/^www\\./,'');}catch(e){}
if(r&&r!==location.hostname){var s=/facebook|fb\\.|instagram|pinterest|pin\\.it/.test(r);n={utm_source:r,utm_medium:s?'social':'referral'};}}
if(n){n.at=Date.now();t=n;try{localStorage.setItem(S,JSON.stringify(t));}catch(e){}}
try{localStorage.removeItem('ev_fbclid');}catch(e){}
if(!t)t={utm_source:'emmavelott.com',utm_medium:'website'};
if(!t.utm_campaign)t.utm_campaign=t.utm_medium==='website'?'direct_visit':/^(social|referral)$/.test(t.utm_medium||'')?'organic':'no_campaign_name';
var page=location.pathname.replace(/^\\/|\\/$|\\.html$/g,'')||'home';
var vp=__VIEW__[page];
if(vp){if(window.fbq)fbq('track','ViewContent',{content_ids:[vp.id],content_type:'product',content_name:vp.name,value:vp.value,currency:'USD'});
if(window.gtag)gtag('event','view_item',{currency:'USD',value:vp.value,items:[{item_id:vp.id,item_name:vp.name,price:vp.value}]});}
function prod(a){var m=a.href.match(/gumroad\\.com\\/l\\/([^/?#]+)/);return m?P[m[1]]:null;}
function ck(n){var m=document.cookie.match(new RegExp('(?:^|; )'+n+'=([^;]*)'));return m?m[1]:'';}
function ga(){var c=ck('_ga').split('.'),s=ck('_ga_BKEVHFKZTW'),o={};
if(c.length>=4)o.ga_cid=c[2]+'.'+c[3];
var m=s.match(/^GS2\\.\\d\\.s(\\d+)/)||s.match(/^GS1\\.\\d\\.(\\d+)/);if(m)o.ga_sid=m[1];return o;}
function tag(a){try{var u=new URL(a.href);K.forEach(function(k){if(t[k]&&!u.searchParams.get(k))u.searchParams.set(k,t[k]);});
u.searchParams.set('utm_term',page.slice(0,100));if(/\\/l\\//.test(u.pathname))u.searchParams.set('wanted','true');
var g=ga();for(var k in g)u.searchParams.set(k,g[k]);a.href=u.toString();}catch(e){}}
function tagAll(){document.querySelectorAll('a[href*="gumroad.com"]').forEach(tag);}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',tagAll);else tagAll();
document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a[href*="gumroad.com"]');if(!a)return;tag(a);
var p=prod(a);if(window.fbq)fbq('track','InitiateCheckout',p?{content_ids:[p.id],content_type:'product',content_name:p.name,value:p.value,currency:'USD',num_items:1}:{content_name:'gumroad_store'});
if(window.gtag)gtag('event','begin_checkout',p?{currency:'USD',value:p.value,items:[{item_id:p.id,item_name:p.name,price:p.value}]}:{});},true);
function kobo(e){if(e.type==='auxclick'&&e.button!==1)return;var a=e.target.closest&&e.target.closest('a[href*="kobo.com/"][href*="/ebook/"],a[href*="kobo.com/"][href*="/audiobook/"]');
if(!a||!window.gtag)return;gtag('event','kobo_click',{book:a.pathname.split('/').pop(),link_url:a.href.split('?')[0],clicked_on:page});}
document.addEventListener('click',kobo,true);document.addEventListener('auxclick',kobo,true);
function store(e){if(e.type==='auxclick'&&e.button!==1)return;var a=e.target.closest&&e.target.closest('.stores a');
if(!a||!window.gtag||/kobo\\.com/.test(a.href))return;gtag('event','store_click',{store:a.hostname.replace(/^www\\./,''),link_url:a.href.split('?')[0],clicked_on:page});}
document.addEventListener('click',store,true);document.addEventListener('auxclick',store,true);
})();
</script>""".replace("__PRODUCTS__", json.dumps(GUMROAD_PRODUCTS, separators=(",", ":"))).replace("__VIEW__", json.dumps(PAGE_PRODUCTS, separators=(",", ":")))
PIXEL = PIXEL.replace("{TRACKING}", TRACKING)


def _ver(path):
    """Short content hash, so browsers fetch a file again whenever it changes."""
    import hashlib
    return hashlib.md5(open(path, "rb").read()).hexdigest()[:8]


CSS_VER = _ver("styles.css")
JS_VER = _ver("bundle-upsell.js")


def head_assets(prefix):
    return f"""<link rel="icon" href="{prefix}favicon.svg" type="image/svg+xml">
<link rel="icon" href="{prefix}favicon.ico" sizes="32x32">
<link rel="apple-touch-icon" href="{prefix}apple-touch-icon.png">
<meta name="theme-color" content="#7a2e33">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS}">
<link rel="stylesheet" href="{prefix}styles.css?v={CSS_VER}">
<script src="/bundle-upsell.js?v={JS_VER}" defer></script>
<meta name="p:domain_verify" content="dcd450609e6fd7a415d088125b18bd74">
{GOOGLE_TAG}
{PIXEL}"""


# Reader list: Gumroad's subscribe form (subscribers live in Gumroad > Emails > Subscribers).
# The form posts into a hidden frame (Gumroad rejects background fetches), then the reader lands on /thanks/ with the free book.
# Without JavaScript it posts straight to Gumroad, which still subscribes them.
GUMROAD_SELLER_ID = "7274186814213"
SUBSCRIBE_ACTION = "https://gumroad.com/follow_from_embed_form"
FREE_BOOK_TITLE = "Twelve Days to Teach a Marquess"
FREE_BOOK_URL = "https://emmavelott.gumroad.com/l/twelve-days-to-teach-a-marquess/ARCMARQUESS"


def signup_form(uid):
    return f"""<form class="signup" action="{SUBSCRIBE_ACTION}" method="post" data-thanks="/thanks/">
          <input type="hidden" name="seller_id" value="{GUMROAD_SELLER_ID}">
          <label class="sr" for="em-{uid}">Email address</label>
          <input id="em-{uid}" name="email" type="email" autocomplete="email" placeholder="Your email address" required>
          <button class="btn btn-primary" type="submit">Get my free book</button>
        </form>
        <p class="signup-note">Free. No spam, and you can unsubscribe with one click.</p>"""


def signup_box(uid, home, heading=f"Get <em>{FREE_BOOK_TITLE}</em> free", extra_class=""):
    return f"""<div class="newsletter is-live {extra_class}" id="newsletter{'' if uid == 'home' else '-' + uid}">
        <span class="kicker">Free for Emma's readers</span>
        <h3>{heading}</h3>
        <p>Join Emma's reader list and get <a href="{home}twelve-days-to-teach-a-marquess/"><em>{FREE_BOOK_TITLE}</em></a>, a clean Regency winter novella, as a free gift. You'll also hear first about new books and sales.</p>
        {signup_form(uid)}
      </div>"""


BUNDLE_FULL = round(sum(float(x["price"]) for x in CORE), 2)
BUNDLE_SAVE = int(100 * (1 - BUNDLE_PRICE / BUNDLE_FULL))


def stack_cover(slug, prefix=""):
    """One cover in a set banner, linked to its own book page."""
    b = next(x for x in BOOKS if x["slug"] == slug)
    return f'      <a href="{prefix}{slug}/"><img src="{prefix}covers/{slug}.jpg" width="500" height="800" alt="{cover_alt(b)}"></a>'


def bundle_feature(prefix=""):
    """Home-page bundle feature, placed straight under the hero."""
    covers = "\n".join(stack_cover(s, prefix) for s in BUNDLE_COVER_ORDER)
    by_slug = {x["slug"]: x for x in BOOKS}
    items = "\n".join(
        f'        <li>{esc(by_slug[s]["title"])} <i>&#183; {esc(", ".join(t.lower() for t in by_slug[s]["tropes"][:2]))}</i></li>'
        for s in [BUNDLE_COVER_ORDER[1], BUNDLE_COVER_ORDER[0], BUNDLE_COVER_ORDER[2]] if s in by_slug)  # centre book listed first
    return f"""  <section class="evb" id="bundle" aria-labelledby="bundle-title">
  <div class="wrap"><div class="evb-card">
    <div class="evb-stack">
{covers}
      <div class="evb-seal" aria-hidden="true"><small>Save</small><strong>{BUNDLE_SAVE}%</strong></div>
    </div>
    <div>
      <p class="evb-kicker">The Emma Velott Regency Collection</p>
      <h2 id="bundle-title">Two brooding dukes, one rakish viscount, <em>and every happily-ever-after</em> in one bundle.</h2>
      <p class="evb-lead">Emma's first three Regency romances, delivered together, so you can binge from the first sigh to the last kiss.</p>
      <ul class="evb-list">
{items}
      </ul>
      <div class="evb-buy"><span class="evb-price"><s>${BUNDLE_FULL:.2f}</s>${BUNDLE_PRICE:.2f}</span><a class="btn-gold" href="{BUNDLE}">Get all three books</a></div>
      <p class="evb-fine">Kindle-friendly EPUB &amp; PDF &#183; DRM free &#183; emailed to you instantly &#183; <a href="{prefix}{BUNDLE_SLUG}/">What's inside</a></p>
    </div>
  </div></div>
  </section>"""


def all_feature():
    """Home-page feature for the six-book Complete Emma Velott Collection, straight under the hero."""
    covers = "\n".join(stack_cover(s) for s in ALL_COVER_ORDER)
    by_slug = {x["slug"]: x for x in BOOKS}
    order = [x["slug"] for x in CORE] + [x["slug"] for x in HOLLY]
    items = "\n".join(
        f'        <li><a href="{s}/">{esc(by_slug[s]["title"])}</a> <i>&#183; {esc(", ".join(t.lower() for t in by_slug[s]["tropes"][:2]))}</i></li>'
        for s in order if s in by_slug)
    return f"""  <section class="evb evb-six" id="bundle" aria-labelledby="bundle-title">
  <div class="wrap"><div class="evb-card">
    <div class="evb-stack">
{covers}
      <div class="evb-seal" aria-hidden="true"><small>Save</small><strong>{ALL_SAVE}%</strong></div>
    </div>
    <div>
      <p class="evb-kicker">{ALL_NAME}</p>
      <h2 id="bundle-title">Six clean Regency romances, <em>all in one set.</em></h2>
      <p class="evb-lead">Three Regency romances and three Christmas novellas, for less than the price of four.</p>
      <div class="evb-buy"><span class="evb-price"><s>${ALL_FULL:.2f}</s>${ALL_PRICE:.2f}</span><a class="btn-gold" href="{ALL_BUNDLE}">Get all six books</a></div>
      <p class="evb-both">Want both sets? <a href="{TWELVE_SLUG}/">See the twelve-book collection</a></p>
      <p class="evb-fine">Kindle-friendly EPUB &amp; PDF &#183; DRM free &#183; emailed to you instantly &#183; <a href="{ALL_SLUG}/">What's inside</a></p>
    </div>
  </div></div>
  </section>"""


def twelve_strip(prefix=""):
    """Slim home-page offer for the twelve-book set, shown above the two six-book banners."""
    return f"""  <section class="tw-strip" aria-label="{TWELVE_NAME}">
  <div class="wrap"><a class="tw-card" href="{TWELVE_BUNDLE}">
    <span class="tw-txt"><b>Best value</b><strong>All twelve books, one set</strong><span><s>${TWELVE_FULL:.2f}</s> ${TWELVE_PRICE:.2f} &#183; save {TWELVE_SAVE}%</span></span>
    <span class="tw-btn">Get all twelve</span>
  </a><p class="tw-more"><a href="{TWELVE_SLUG}/">See what's inside</a></p></div>
  </section>"""


def whit_offer_line(prefix):
    return (f'<p class="hb-offer">Or get <a href="{WHIT_BUNDLE}">all six Whitlock Brothers books for ${WHIT_PRICE:.2f}</a>'
            f' and save {WHIT_SAVE}%. <a class="more-link" href="{prefix}{WHIT_SLUG}/">See the set</a></p>')


def whit_feature(prefix=""):
    """Banner for the six-book Whitlock Brothers Collection (home page, books page, Christmas page)."""
    if not WHIT:
        return ""
    order = [WHIT[i]["slug"] for i in (3, 1, 0, 2, 4, 5)] if len(WHIT) == 6 else [b["slug"] for b in WHIT]
    covers = "\n".join(stack_cover(s, prefix) for s in order)
    items = "\n".join(
        f'        <li><a href="{prefix}{b["slug"]}/">{esc(b["title"])}</a> <i>&#183; {esc(", ".join(t.lower() for t in b["tropes"][:2]))}</i></li>'
        for b in WHIT)
    return f"""  <section class="evb evb-six" id="whitlock" aria-labelledby="whitlock-title">
  <div class="wrap"><div class="evb-card">
    <div class="evb-stack">
{covers}
      <div class="evb-seal" aria-hidden="true"><small>Save</small><strong>{WHIT_SAVE}%</strong></div>
    </div>
    <div>
      <p class="evb-kicker">New this winter</p>
      <h2 id="whitlock-title">The Whitlock Brothers Series, <em>six Christmas Regency romances.</em></h2>
      <p class="evb-lead">Three brothers, three officers and six clean Christmas love stories. Get the whole series for less than the price of four books.</p>
      <div class="evb-buy"><span class="evb-price"><s>${WHIT_FULL:.2f}</s>${WHIT_PRICE:.2f}</span><a class="btn-gold" href="{WHIT_BUNDLE}">Get all six Whitlock books</a></div>
      <p class="evb-both">Want both sets? <a href="{prefix}{TWELVE_SLUG}/">See the twelve-book collection</a></p>
      <p class="evb-fine">Kindle-friendly EPUB &amp; PDF &#183; DRM free &#183; emailed to you instantly &#183; <a href="{prefix}{WHIT_SLUG}/">What's inside</a></p>
    </div>
  </div></div>
  </section>"""


def site_header(home):
    return f"""<div class="ev-ribbon"><a href="{TWELVE_BUNDLE}"><span class="long"><b>Best value</b> {TWELVE_NAME}, twelve books in one set, {TWELVE_SAVE}% off</span><span class="short"><b>Twelve books</b> in one set, {TWELVE_SAVE}% off</span><span class="go">Get the set &#8594;</span></a></div>
<div class="strip"><a href="{home or './'}#newsletter">Get a free winter novella</a><span>&#183;</span>Ebooks delivered in moments<span>&#183;</span>Read on any device</div>
<header class="masthead">
  <div class="wrap">
    <p class="tag">Clean Regency Romance</p>
    <a class="name" href="{home or './'}">Emma Velott</a>
  </div>
  <nav class="mainnav" aria-label="Main">
    <ul>
      <li><a href="{home}books/"><span class="nl-long">The </span>Books</a></li>
      <li><a href="{home}{WHIT_SLUG}/"><span class="nl-long">The </span>Whitlocks</a></li>
      <li><a href="{home}{HOLLY_SLUG}/">Winter<span class="nl-long"> Novellas</span></a></li>
      <li><a href="{home}#how">How It Works</a></li>
      <li><a href="{home}about/"><span class="nl-long">A Note from Emma</span><span class="nl-short">About</span></a></li>
      <li><a href="{home}about/#follow">Follow</a></li>
    </ul>
  </nav>
</header>"""


GAL_JS = """<script>(function(){var g=document.getElementById('gal');if(!g)return;var t=g.querySelector('.gal-track'),s=t.children,c=g.querySelector('.gal-cap'),d=g.querySelector('.gal-dots').children,i=0;function sync(){i=Math.round(t.scrollLeft/t.clientWidth);c.textContent=s[i].getAttribute('data-cap');for(var k=0;k<d.length;k++)d[k].className=k===i?'on':'';var pb=document.getElementById('pp-blurb');if(pb){if(!pb._o)pb._o=pb.innerHTML;var tp=document.querySelectorAll('.pb-tpl');if(pb._i!==i){pb._i=i;pb.innerHTML=i>0&&tp[i-1]?tp[i-1].innerHTML:pb._o;var pt=document.getElementById('pp-points');if(pt)pt.style.display=i>0?'none':''}}}function go(n){t.scrollTo({left:((n+s.length)%s.length)*t.clientWidth})}var r;t.addEventListener('scroll',function(){clearTimeout(r);r=setTimeout(sync,60)},{passive:true});g.querySelector('.gal-prev').onclick=function(){go(i-1)};g.querySelector('.gal-next').onclick=function(){go(i+1)};t.addEventListener('keydown',function(e){if(e.key==='ArrowRight')go(i+1);if(e.key==='ArrowLeft')go(i-1)});sync()})();</script>"""


def lean_header(home):
    """Header for the set landing pages: the name only, no ribbons and no menu."""
    return f"""<header class="masthead lean-mast">
  <div class="wrap">
    <a class="name" href="{home or './'}">Emma Velott</a>
    <p class="tag">Clean Regency Romance</p>
  </div>
</header>"""


def site_footer(home):
    return f"""<footer>
  <div class="wrap">
    <a class="name" href="{home or './'}">Emma Velott</a>
    <nav class="fcols" aria-label="Footer">
      <ul>
        <li><a href="{home}books/">All the books</a></li>
        <li><a href="{home}books-in-order/">Books in order</a></li>
        <li><a href="{home}{WHIT_SLUG}/">The Whitlock Brothers</a></li>
        <li><a href="{home}{HOLLY_SLUG}/">Hollybourne novellas</a></li>
      </ul>
      <ul>
        <li><a href="{home}reading-guides/">Reading guides</a></li>
        <li><a href="{home}regency-romance-quiz/">Hero quiz</a></li>
        <li><a href="{home}regency-name-generator/">Name generator</a></li>
        <li><a href="{home}about/">About Emma</a></li>
      </ul>
      <ul>
        <li><a href="https://www.instagram.com/emmavelott/" target="_blank" rel="noopener">Instagram</a></li>
        <li><a href="{FACEBOOK}" target="_blank" rel="noopener">Facebook</a></li>
        <li><a href="{PINTEREST}" target="_blank" rel="noopener">Pinterest</a></li>
        <li><a href="{GOODREADS}" target="_blank" rel="noopener">Goodreads</a></li>
      </ul>
    </nav>
    <p class="fbase"><span>&#169; {datetime.date.today().year} Emma Velott</span> <a href="{home}{CONTACT_SLUG}/">Contact</a> <a href="{home}{POLICY_SLUG}/">Refunds</a> <a href="{home}{PRIVACY_SLUG}/">Privacy</a></p>
  </div>
</footer>"""


def tropes_html(tropes):
    return "<span>&#183;</span>".join(esc(t) for t in tropes)


# Sticky buy bar: a slim bar fixed to the bottom of the screen on book and set pages.
# It appears only while no main buy button is on screen, so the price and the way to
# pay are always one tap away, however far the reader has scrolled.
STICKY_JS = """<script>
(function(){var bar=document.getElementById('ev-sticky');if(!bar||!('IntersectionObserver' in window))return;
var btns=[].slice.call(document.querySelectorAll('main a.btn-primary[href*="gumroad.com"],main a.btn-gold[href*="gumroad.com"]'));if(!btns.length)return;
var seen=new Set();function upd(){var on=seen.size===0;bar.classList.toggle('on',on);document.body.classList.toggle('has-sticky',on);}
var io=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting)seen.add(e.target);else seen.delete(e.target);});upd();});
btns.forEach(function(b){io.observe(b);});})();
</script>"""


def sticky_buy(name, price, href, cta, was="", fmt="Kindle-friendly EPUB &amp; PDF"):
    was = f"<s>${was}</s>" if was else ""
    return f"""<div class="ev-sticky" id="ev-sticky">
  <div class="ev-sticky-in">
    <span class="ev-sticky-txt"><strong>{name}</strong><span>{was}${price} &#183; {fmt}</span></span>
    <a class="btn btn-primary" href="{href}">{cta}</a>
  </div>
</div>
{STICKY_JS}"""


KOBO_GUIDE_SLUG = "what-is-kobo"
KOBO_WHAT = f'<a class="kobo-what" href="/{KOBO_GUIDE_SLUG}/">What is Kobo?</a>'  # left off book pages, where "See how" goes to the same guide
KOBO_LOGO = "store-logos/rakuten-kobo.png"  # official logo from Kobo Writing Life


def kobo_link(b):
    """Quiet 'Also on Kobo' line with the official logo, plus a link to the Kobo guide."""
    mark = (f'<img src="/{KOBO_LOGO}" width="1062" height="254" alt="Rakuten Kobo">' if os.path.exists(KOBO_LOGO) else "Kobo")
    return (f'\n            <span class="kobo-line"><a class="kobo-link" href="{b["kobo"]}" target="_blank" rel="noopener" '
            f'aria-label="{esc(b["title"])} on Rakuten Kobo"><span>Also on</span> {mark}</a>'
            f'{KOBO_WHAT}</span>')


def store_links(b):
    """Single book pages: a quiet second choice under the buy button. Apple asks for its badge to come first."""
    title = esc(b["title"])
    link = lambda cls, url, name, inner: (f'<a class="{cls}" href="{esc(url)}" target="_blank" rel="noopener" '
                                          f'aria-label="{title} on {esc(name)}">{inner}</a>')
    main = link("store-apple", b["apple"], "Apple Books", '<img src="/store-logos/apple-books.png" width="267" height="101" alt="Get it on Apple Books">')
    if b.get("kobo"):
        main += link("store-kobo", b["kobo"], "Rakuten Kobo", f'<img src="/{KOBO_LOGO}" width="1062" height="254" alt="Rakuten Kobo">')
    if b.get("bn"):
        main += link("store-bn", b["bn"], "Barnes & Noble", '<img src="/store-logos/barnes-noble.png" width="568" height="48" alt="Barnes &amp; Noble">')
    more = ""
    if b.get("stores"):
        more = ('<details class="store-more"><summary>More storefronts</summary><div>'
                + "".join(link("store-text", u, n, esc(n)) for n, u in b["stores"]) + "</div></details>")
    return f'\n            <div class="stores"><span class="stores-label">Also on</span>{main}{more}</div>'


def buy_row(b, extra="", stores=False):
    kobo = ""
    if stores and b.get("apple"):
        kobo = store_links(b)
    elif b.get("kobo"):
        kobo = kobo_link(b)
    if b.get("audiobook"):
        kobo += f'\n            <a class="store-link" href="/{b["slug"]}/audiobook/">Also an audiobook</a>'
    label = "Pre-order the ebook" if b.get("preorder") else "Buy the ebook"
    fmt = f"Kindle-friendly EPUB &amp; PDF &#183; {RELEASE_NOTE}" if b.get("preorder") else "Kindle-friendly EPUB &amp; PDF"
    # "list" is the regular price; while it is set the page shows it crossed out beside the launch price.
    was = f'<s class="was">${b["list"]}</s>' if b.get("list") else ""
    if b.get("list"):
        fmt = "Christmas launch price &#183; " + fmt
    return f"""<div class="buy-row">
            <span class="price">{was}${b['price']}</span>
            <a class="btn btn-primary" href="{b['buy']}">{label}</a>
            <span class="format">{fmt}</span>{kobo}{extra}
          </div>"""


def holly_offer_line(prefix):
    """One line under a Hollybourne buy button pointing at the three-book set."""
    verb = "pre-order" if HOLLY_PREORDER else "get"
    return (f'<p class="hb-offer">Or {verb} <a href="{HOLLY_BUNDLE}">all three Hollybourne novellas for ${HOLLY_PRICE:.2f}</a>'
            f' and save {HOLLY_SAVE}%. <a class="more-link" href="{prefix}{HOLLY_SLUG}/">See the set</a></p>')


def book_card(b, prefix="", tropes=3):
    return f"""      <article class="book" id="{b['slug']}">
        <div class="frame"><a href="{prefix}{b['slug']}/"><img src="{prefix}covers/{b['slug']}.jpg" width="500" height="800" loading="lazy" alt="{cover_alt(b)}"></a></div>
        <div>
          <span class="kicker">{esc(b['kicker'])}</span>
          <h3><a href="{prefix}{b['slug']}/">{esc(b['title'])}</a></h3>
          <p class="subtitle">{esc(b['subtitle'])}</p>
          <p class="tropes">{tropes_html(b['tropes'][:tropes])}</p>
          <p class="blurb">{esc(b['short'])}</p>
          {buy_row(b, chr(10) + '            <a class="more-link" href="' + prefix + b['slug'] + '/">Read more about this book</a>')}
        </div>
      </article>"""


def holly_feature(prefix="", h="h2", ident="hollybourne"):
    """The three-novella set: fanned covers, price, one button. Used on the home page,
    the series page and the Christmas page."""
    if not HOLLY:
        return ""
    covers = "\n".join(stack_cover(b["slug"], prefix) for b in HOLLY)
    items = "\n".join(
        f'        <li><a href="{prefix}{b["slug"]}/">{esc(b["title"])}</a> <i>&#183; {esc(", ".join(t.lower() for t in b["tropes"][:2]))}</i></li>'
        for b in HOLLY)
    cta = "Pre-order all three" if HOLLY_PREORDER else "Get all three novellas"
    fine = (f"Kindle-friendly EPUB &amp; PDF &#183; DRM free &#183; {RELEASE_NOTE}" if HOLLY_PREORDER
            else "Kindle-friendly EPUB &amp; PDF &#183; DRM free &#183; emailed to you instantly")
    return f"""  <section class="evb evb-xmas" id="{ident}" aria-labelledby="{ident}-title">
  <div class="wrap"><div class="evb-card">
    <div class="evb-stack">
{covers}
      <div class="evb-seal" aria-hidden="true"><small>Save</small><strong>{HOLLY_SAVE}%</strong></div>
    </div>
    <div>
      <p class="evb-kicker">New this winter &#183; {HOLLY_NAME}</p>
      <{h} id="{ident}-title">An earl, a duke and a marquess, <em>one snowbound village</em> and twelve days of Christmas.</{h}>
      <p class="evb-lead">Three light-hearted, clean Regency Christmas novellas set in the same Yorkshire dale. Each stands alone, so start with whichever hero you like best.</p>
      <ul class="evb-list">
{items}
      </ul>
      <div class="evb-buy"><span class="evb-price"><s>${HOLLY_FULL:.2f}</s>${HOLLY_PRICE:.2f}</span><a class="btn-gold" href="{HOLLY_BUNDLE}">{cta}</a></div>
      <p class="evb-fine">{fine}</p>
    </div>
  </div></div>
  </section>"""


def sample_link(b, prefix=""):
    if b["slug"] not in SAMPLES:
        return ""
    return f'<p class="sample-link"><a href="{prefix}sample/">Read the first chapter free</a></p>'


def audio_block(b, prefix="../"):
    """Audiobook box on a book page: cover, a listen-free sample and a buy button."""
    a = b.get("audiobook")
    if not a:
        return ""
    return f"""<div class="audio-box">
          <a class="audio-cover" href="{prefix}{b['slug']}/audiobook/"><img src="{prefix}audio/{b['slug']}-audiobook.jpg" width="110" height="110" loading="lazy" alt="{esc(b['title'])} audiobook cover"></a>
          <div>
            <h2>Prefer to listen?</h2>
            <p>The <a href="{prefix}{b['slug']}/audiobook/">audiobook edition</a>, {esc(a['length'])}. M4B with chapters and MP3 files, DRM free.</p>
            <audio controls preload="none" src="{prefix}{a['sample']}">Your browser cannot play the sample.</audio>
            <p class="audio-buy"><span class="price">${a['price']}</span> <a class="btn btn-audio" href="{a['buy']}">Buy the audiobook</a></p>
          </div>
        </div>"""


def build_audiobook(b):
    """The audiobook's own page at /<book>/audiobook/, with the ebook offered underneath."""
    a = b["audiobook"]
    url = f"{SITE}/{b['slug']}/audiobook/"
    img = f"{SITE}/audio/{b['slug']}-audiobook.jpg"
    alt = f"{esc(b['title'])} audiobook cover"
    title = f"{b['title']} Audiobook | Emma Velott"
    node = product_node(url, f"{b['title']} (Audiobook)", " ".join(a["blurb"]), [img], a["sku"], a["price"], a["buy"],
                        alternativeHeadline="A Clean Regency Christmas Romance Audiobook", datePublished=a["date"],
                        duration=a["duration"], publisher={"@type": "Person", "name": "Emma Velott"})
    node["@type"] = ["Audiobook", "Product"]
    node["bookFormat"] = "https://schema.org/AudiobookFormat"
    ld = {"@context": "https://schema.org", "@graph": [node, {
        "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": b["title"], "item": f"{SITE}/{b['slug']}/"},
            {"@type": "ListItem", "position": 3, "name": "Audiobook", "item": url}]}]}
    blurb = "\n".join(f"          <p>{esc(p)}</p>" for p in a["blurb"])
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(a['meta'])}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="product">
<meta property="product:price:amount" content="{float(a['price']):.2f}">
<meta property="product:price:currency" content="USD">
<meta property="og:availability" content="instock">
<meta property="og:site_name" content="Emma Velott">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(a['meta'])}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{img}">
<meta property="og:image:alt" content="{alt}">
<meta name="twitter:card" content="summary_large_image">
{head_assets('../../')}
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
{site_header('../../')}
<main id="main">
  <div class="wrap">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="../../">Home</a><span>&#8250;</span><a href="../">{esc(b['title'])}</a><span>&#8250;</span>Audiobook</nav>
  </div>
  <article class="bp">
    <div class="wrap bp-grid">
      <div class="bp-cover sq"><img src="../../audio/{b['slug']}-audiobook.jpg" width="600" height="600" fetchpriority="high" alt="{alt}"></div>
      <div>
        <span class="kicker">Audiobook</span>
        <h1>{esc(b['title'])}</h1>
        <p class="subtitle">A clean Regency Christmas romance audiobook by Emma Velott</p>
        <p class="tropes">{tropes_html(b['tropes'])}</p>
        <div class="buy-row">
          <span class="price">${a['price']}</span>
          <a class="btn btn-primary" href="{a['buy']}">Buy the audiobook</a>
          <span class="format">{esc(a['length'])} &#183; M4B &amp; MP3</span>
        </div>
        <div class="listen">
          <h2>Listen to a free sample</h2>
          <audio controls preload="none" src="../../{a['sample']}">Your browser cannot play the sample.</audio>
        </div>
        <p class="small">Secure checkout through Gumroad. Your download link is emailed to you straight away. {TAX_NOTE}</p>
        <p class="hook">{esc(a['hook'])}</p>
        <div class="bp-blurb">
{blurb}
        </div>
        <ul class="facts">
          <li><strong>Running time</strong>{esc(a['length'])}, in 14 tracks</li>
          <li><strong>Files</strong>One M4B with chapter markers, plus all 14 tracks as MP3s. DRM free</li>
          <li><strong>Plays on</strong>Apple Books, most audiobook apps, and any phone or computer that plays MP3s</li>
          <li><strong>Series</strong><a href="../../{HOLLY_SLUG}/">{HOLLY_NAME}</a>. It stands alone, so you can start here.</li>
          <li><strong>Heat level</strong>Clean and closed-door</li>
          <li><strong>Ending</strong>Happily ever after</li>
        </ul>
        <div class="audio-box read-box">
          <a class="audio-cover" href="../"><img src="../../covers/{b['slug']}.jpg" width="500" height="800" loading="lazy" alt="{cover_alt(b)}"></a>
          <div>
            <h2>Prefer to read it?</h2>
            <p>The <a href="../">{esc(b['title'])} ebook</a>, {esc(b['length'][0].lower() + b['length'][1:])}. Kindle-friendly EPUB and PDF, DRM free.</p>
            <p class="audio-buy"><span class="price">${b['price']}</span> <a class="btn btn-audio" href="{b['buy']}">Buy the ebook</a></p>
          </div>
        </div>
      </div>
    </div>
  </article>
</main>
{sticky_buy(esc(b['title']), a['price'], a['buy'], 'Buy the audiobook', fmt='Audiobook, M4B &amp; MP3')}
{site_footer('../../')}
</body>
</html>
"""


def build_sample(b):
    s = SAMPLES[b["slug"]]
    url = f"{SITE}/{b['slug']}/sample/"
    title = f"First Chapter Free: {b['title']}"
    desc = f"Read the opening of {b['title']}, {b['subtitle'].lower()} by Emma Velott, free online."
    def para(p):
        if p == "* * *":
            return '      <p class="sample-break">* * *</p>'
        return "      <p>" + re.sub(r"\*([^*]+)\*", r"<em>\1</em>", esc(p)) + "</p>"
    paras = "\n".join(para(p) for p in s["paras"])
    for extra in s.get("more", []):
        paras += f'\n      <h2 class="sample-heading">{esc(extra["heading"])}</h2>\n' + "\n".join(para(p) for p in extra["paras"])
    if b.get("series") == "hollybourne":
        also = f'Or get all three Hollybourne novellas together for ${HOLLY_PRICE:.2f} in <a href="{HOLLY_BUNDLE}">the Hollybourne Christmas set</a>.'
    elif b.get("series") == "whitlock":
        also = f'Or get all six Whitlock Brothers books together for ${WHIT_PRICE:.2f} in <a href="{WHIT_BUNDLE}">{WHIT_NAME}</a>.'
    else:
        also = f'Or get all three books together for ${BUNDLE_PRICE:.2f} in <a href="{BUNDLE}">the Emma Velott Regency Collection</a>.'
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="Emma Velott">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}/covers/{b['slug']}.jpg">
{head_assets('../../')}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
{site_header('../../')}
<main id="main">
  <div class="wrap">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="../../">Home</a><span>&#8250;</span><a href="../">{esc(b['title'])}</a><span>&#8250;</span>Free sample</nav>
  </div>
  <article class="section sample">
    <div class="wrap narrow">
      <span class="kicker">Free sample</span>
      <h1>{esc(b['title'])}</h1>
      <p class="subtitle">{esc(b['subtitle'])} by Emma Velott</p>
      <h2 class="sample-heading">{esc(s['heading'])}</h2>
{paras}
      <div class="sample-end">
        <p class="hook">Want to know what happens next?</p>
        {buy_row(b)}
        <p class="small">{also}</p>
      </div>
    </div>
  </article>
</main>
{site_footer('../../')}
</body>
</html>
"""


def review_cards(reviews, show_book):
    out = []
    by_slug = {b["slug"]: b for b in BOOKS}
    for r in reviews:
        who = esc(r["name"])
        more = ""
        if r.get("url"):
            label = {"Goodreads": "Read it on Goodreads", "Gumroad": "See it on Gumroad"}.get(r.get("source"), "See it on " + r.get("source", "the web"))
            more = f'<a class="review-more" href="{esc(r["url"])}" target="_blank" rel="noopener nofollow" aria-label="{esc(label)}, review by {who}">{esc(label)}</a>'
        book = ""
        if show_book and "set" in r:
            book = ", about the whole set"
        elif show_book:
            b = by_slug[r["book"]]
            book = f' about <a href="{b["slug"]}/"><em>{esc(b["title"])}</em></a>'
        stars = ""
        if r.get("stars"):
            n = r["stars"]
            stars = f'<div class="stars" role="img" aria-label="{n:g} out of 5 stars">{"&#9733;" * int(n)}{"&#189;" if n % 1 else ""}</div>'
        out.append(f"""<figure class="review">
  {stars}<blockquote>&#8220;{esc(r['quote'])}&#8221;</blockquote>
  <figcaption>{who}{book}{more}</figcaption>
</figure>""")
    return "\n".join(out)


def set_review_pool(set_slug, book_slugs, limit):
    """The set's own reviews first, then one per book in turn so no single book fills the page."""
    picked = [r for r in SET_REVIEWS if r["set"] == set_slug]
    queues = [[r for r in REVIEWS if r["book"] == s] for s in dict.fromkeys(r["book"] for r in REVIEWS) if s in book_slugs]
    while any(queues) and len(picked) < limit:
        for q in queues:
            if q and len(picked) < limit:
                picked.append(q.pop(0))
    return picked


def cover_row(books, prefix=""):
    """Compact row of linked covers with titles, used on the home page."""
    items = "\n".join(
        f'        <a class="cover-tile" href="{prefix}{b["slug"]}/"><img src="{prefix}covers/{b["slug"]}.jpg" width="500" height="800" loading="lazy" alt="{cover_alt(b)}"><span>{esc(b["title"])}</span></a>'
        for b in books)
    return f"""      <div class="cover-row">
{items}
      </div>"""


def buy_tiles(books, prefix=""):
    """Home-page cover grid: each tile links to the book page and carries its own buy button."""
    items = "\n".join(
        f'        <div class="cover-tile"><a href="{prefix}{b["slug"]}/"><img src="{prefix}covers/{b["slug"]}.jpg" width="500" height="800" loading="lazy" alt="{cover_alt(b)}"><span>{esc(b["title"])}</span></a>'
        f'<a class="tile-buy" href="{b["buy"]}">{"Pre-order" if b.get("preorder") else "Buy the ebook"}</a></div>'
        for b in books)
    return f"""      <div class="cover-row">
{items}
      </div>"""


BOOKS_SLUG = "books"


def build_books_page():
    """All books on one page: the novels first, then the Hollybourne novellas."""
    url = f"{SITE}/{BOOKS_SLUG}/"
    title = "All Books | Clean Regency Romance by Emma Velott"
    desc = "Every clean Regency romance by Emma Velott in one place: duke romances, a rakish viscount, the Hollybourne Christmas Novellas and The Whitlock Brothers. Ebooks in EPUB and PDF."
    ld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "CollectionPage", "name": "Books by Emma Velott", "url": url, "description": desc,
             "mainEntity": {"@type": "ItemList", "itemListElement": [
                 {"@type": "ListItem", "position": i + 1, "url": f"{SITE}/{b['slug']}/", "name": b["title"]}
                 for i, b in enumerate(CORE + HOLLY + WHIT)]}},
            {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
                {"@type": "ListItem", "position": 2, "name": "Books", "item": url}]},
        ],
    }
    holly = ""
    if HOLLY:
        holly = f"""  <section class="section" id="christmas" aria-labelledby="christmas-title">
    <div class="wrap">
      <div class="section-head">
        <h2 id="christmas-title">{HOLLY_NAME}</h2>
        <p>Three clean Christmas novellas, one Yorkshire village, read in any order. <a class="more-link" href="../{HOLLY_SLUG}/">See the set and save {HOLLY_SAVE}%</a></p>
      </div>
{chr(10).join(book_card(b, "../") for b in HOLLY)}
    </div>
  </section>"""
    whit = ""
    if WHIT:
        whit = f"""  <section class="section" id="whitlock-books" aria-labelledby="whitlock-books-title">
    <div class="wrap">
      <div class="section-head">
        <h2 id="whitlock-books-title">The Whitlock Brothers</h2>
        <p>Six linked Christmas novellas about three brothers and three officers, each with its own couple. <a class="more-link" href="../{WHIT_SLUG}/">See the set and save {WHIT_SAVE}%</a></p>
      </div>
{chr(10).join(book_card(b, "../") for b in WHIT)}
    </div>
  </section>"""
    holly = whit + "\n" + holly
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Emma Velott">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}/covers/{CORE[0]['slug']}.jpg">
<meta name="twitter:card" content="summary_large_image">
{head_assets('../')}
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
{site_header('../')}
<main id="main">
  <div class="wrap">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="../">Home</a><span>&#8250;</span>Books</nav>
  </div>
  <section class="section tinted" style="padding-top:36px" id="novels" aria-labelledby="books-title">
    <div class="wrap">
      <div class="section-head">
        <span class="kicker">Clean Regency romance by Emma Velott</span>
        <h1 id="books-title" style="font-size:clamp(36px,4.6vw,52px)">The Books</h1>
        <p>Grumpy dukes, scarred dukes and one rakish viscount, in clean Regency love stories with a happily-ever-after well earned.</p>
        <p><a class="more-link" href="../clean-duke-romance-books/">Clean duke romances</a> &#183; <a class="more-link" href="../{HOLLY_SLUG}/">The Hollybourne Christmas Novellas</a> &#183; <a class="more-link" href="../{WHIT_SLUG}/">The Whitlock Brothers</a></p>
      </div>
{chr(10).join(book_card(b, "../") for b in CORE)}
    </div>
  </section>
{holly}
{whit_feature('../')}
{bundle_feature("../")}
  <section class="section" style="padding-top:0">
    <div class="wrap narrow">
      {signup_box("books", "../")}
    </div>
  </section>
</main>
{site_footer('../')}
</body>
</html>
"""


# ---------- home page ----------

HOME_CSS = """<style>
.hm .hw{max-width:1120px;margin:0 auto;padding:0 24px}
.hm h2{font-size:clamp(28px,3.4vw,40px);font-weight:500;line-height:1.2;text-align:center;text-wrap:balance;margin:0}
.hsec{padding:clamp(52px,7vw,88px) 0}
.hsec .sub{text-align:center;margin:10px 0 0;color:var(--ink-soft);font-size:17px}
.htint{background:#efe6d4}
.hgold{display:inline-flex;align-items:center;justify-content:center;min-height:58px;padding:12px 40px;border-radius:6px;background:#e6cd98;color:#1d3129;font-weight:700;font-size:18px;text-decoration:none}
.hgold:hover{background:#f0dcb0}
.hhero{position:relative;overflow:hidden;background:#1d3129;color:var(--paper);text-align:center;padding:clamp(44px,6vw,80px) 0 clamp(44px,5vw,72px)}
.hhero>img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;opacity:.1;mix-blend-mode:luminosity}
.hhero .hw{position:relative}
.hhero .hset{margin:0 0 14px;font-weight:600;font-size:17px;color:#e6cd98}
.hhero h1{max-width:900px;margin:0 auto;color:inherit;font-weight:500;font-size:clamp(34px,5vw,60px);text-wrap:balance}
.hhero h1 em{color:#e6cd98}
.hhero .hlead{max-width:660px;margin:20px auto 0;font-family:var(--display);font-size:clamp(18px,2vw,22px);line-height:1.55;text-wrap:balance}
.hwall{display:grid;grid-template-columns:repeat(6,1fr);gap:clamp(12px,1.8vw,22px);margin:clamp(32px,4vw,46px) 0 0}
.hwall img{width:100%;aspect-ratio:5/8;object-fit:cover;border-radius:4px;box-shadow:0 14px 30px rgba(0,0,0,.4)}
.hprice{font-family:var(--display);font-size:46px;line-height:1.1;margin:0}
.hhero .hprice{margin-top:40px;color:#e6cd98}
.hwas{margin:8px 0 22px;font-size:17px;text-wrap:balance}
.hhero .hmore{margin:16px 0 0;font-size:16px}
.hhero .hero-trust{margin:12px 0 0;font-size:15px;color:#e9dfc8}
.hquotes{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,290px),1fr));gap:24px;max-width:1000px;margin:0 auto}
.hquotes figure{margin:0;padding:28px;background:#fffdf8;border-radius:10px}
.hquotes blockquote{margin:0}
.hquotes.big blockquote{font-family:var(--display);font-size:21px;line-height:1.5}
.hquotes figcaption{margin-top:14px;font-size:15px;line-height:1.6;color:var(--ink-soft)}
.htease{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr));gap:clamp(32px,5vw,72px);align-items:center}
.hm .htease h2{text-align:left;margin-bottom:18px}
.htease p{margin:0 0 16px}
.htease img{width:100%;border-radius:10px}
.htropes{list-style:none;margin:24px 0 0;padding:0;display:flex;flex-wrap:wrap;gap:10px}
.htropes li{padding:6px 16px;border-radius:99px;background:#fffdf8;font-size:16px}
.hshelf{margin-top:clamp(44px,5vw,68px);scroll-margin-top:20px}
.hshelf>h3{font-weight:500;font-size:clamp(24px,2.6vw,30px);color:var(--green);margin:0 0 6px}
.hshelf>p{margin:0 0 24px}
.hbooks{display:grid;grid-template-columns:repeat(3,1fr);gap:44px 32px}
.hbk{display:flex;flex-direction:column}
.hbk-c{position:relative;display:block;border-radius:10px;padding:28px}
.hbk-c img{width:200px;margin:0 auto;border-radius:3px;box-shadow:0 10px 24px rgba(43,38,34,.25)}
.hbk-a{position:absolute;top:12px;left:12px;background:var(--green);color:#fffdf8;font-size:14px;font-weight:600;line-height:1;padding:7px 10px;border-radius:4px}
.hbk-t{display:flex;flex-direction:column;flex:1;padding-top:18px}
.hbk .k{margin:0 0 4px;font-size:15px;font-weight:600;color:var(--claret)}
.hbk h4{margin:0 0 8px;font-family:var(--display);font-weight:600;font-size:23px;line-height:1.25;text-wrap:balance}
.hbk h4 a{text-decoration:none}.hbk h4 a:hover{color:var(--claret)}
.hbk .d{margin:0 0 14px;font-size:17px;line-height:1.6}
.hbb{display:flex;flex-wrap:wrap;align-items:center;gap:6px 18px;margin-top:auto}
.hbb .btn{padding:10px 26px}
.hbb .see{display:inline-flex;align-items:center;min-height:44px;font-size:16px;color:var(--green);text-underline-offset:4px}
.hpull{background:var(--claret);color:#fbf3e6;text-align:center;padding:clamp(52px,7vw,88px) 24px}
.hpull p{margin:0}
.hpull .q{font-family:var(--display);font-style:italic;font-size:clamp(27px,3.4vw,42px);line-height:1.35}
.hpull a{display:inline-block;margin-top:14px;font-size:17px;text-underline-offset:4px}
.hm .hoffer{text-align:center;max-width:608px}
.hoffer .hprice{margin-top:18px;font-size:58px;color:var(--claret)}
.hoffer ul{list-style:none;max-width:450px;margin:0 auto 28px;padding:0;text-align:left;display:grid;gap:10px;font-size:17px}
.hoffer .btn{width:100%;min-height:62px;font-size:18px;font-weight:700}
.hoffer .fine{margin:14px 0 0;font-size:15px;color:var(--ink-soft)}
.hsets{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,400px),1fr));gap:24px;margin-top:36px}
.hs{display:grid;grid-template-columns:150px 1fr;gap:20px;align-items:center;background:#fffdf8;border-radius:10px;padding:18px}
.hs img{width:100%;border-radius:6px}
.hs h3{font-size:22px;line-height:1.25;margin:0 0 6px}
.hs p{margin:0 0 12px;font-size:16px;line-height:1.55}
.hguides{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin-top:32px}
.hguides a{display:flex;align-items:center;min-height:64px;background:#fffdf8;border-radius:8px;padding:12px 18px;font-size:17px;font-weight:600;line-height:1.4;text-decoration:none}
.hguides a:hover{text-decoration:underline;text-underline-offset:4px}
.hhow{list-style:none;margin:34px 0 0;padding:0;display:grid;grid-template-columns:repeat(3,1fr);gap:24px 40px}
.hhow h3{font-size:22px;margin:0 0 6px}
@media(max-width:860px){.hbooks{grid-template-columns:1fr;gap:32px}.hbk{flex-direction:row;gap:16px;align-items:flex-start}.hbk-c{flex:0 0 128px;padding:14px}.hbk-c img{width:100px}.hbk-a{top:6px;left:6px;font-size:12px;padding:6px 7px}.hbk-t{padding-top:0;min-width:0}.hbk h4{font-size:20px}.hhow,.hguides{grid-template-columns:1fr}}
@media(max-width:640px){.hwall{grid-template-columns:repeat(4,1fr)}.hhero .hgold{width:100%;max-width:340px}.hs{grid-template-columns:104px 1fr;gap:16px;padding:14px;align-items:start}.hs h3{font-size:19px}}
</style>"""


# Card colour and, where the home page wants something shorter than the book's own hook, the line under the title.
HOME_CARD = {
    "a-jilted-bride-for-the-battle-scarred-duke": ("#c3cbd6", "Jilted in front of three hundred people, she takes a post at a house nobody has visited in four years."),
    "a-fiery-widow-for-the-cold-duke": ("#eccbc3", ""),
    "the-rakish-viscounts-pretend-wife": ("#ecdcb0", "One snowbound inn, one room, and a governess who agrees to be his wife until the storm lifts."),
    "twelve-days-to-keep-an-earl": ("#bfcfc0", ""),
    "twelve-nights-to-trust-a-duke": ("#ecdcb0", "She can spot a forgery from across a room. She has yet to spot the one standing in front of her."),
    "twelve-days-to-teach-a-marquess": ("#e3c3c0", ""),
    "the-duke-hates-christmas": ("#f3dcc0", ""),
    "the-rake-loves-christmas": ("#bfcfc0", ""),
    "the-captain-comes-home-for-christmas": ("#bcc2d2", ""),
    "the-major-stops-a-christmas-elopement": ("#cfc0d6", ""),
    "the-lieutenant-courts-his-wife-for-christmas": ("#eccbc3", "He must court his own wife, who has come home with a deed of separation for him to sign."),
    "the-surgeon-proposes-by-christmas": ("#ecdcb0", "She is interviewing husbands. He is the man who gets her house if she fails, and the only one who has passed."),
}
# Reader quotes on the home page: (Instagram name, book, the words used). Each is cut from reviews.json, never reworded.
HOME_QUOTES_TOP = [
    ("@readwithamy84", "the-rakish-viscounts-pretend-wife", "I was sucked in at the first sentence. Laughing by the second and completely hooked by the third."),
    ("@be_bookish_book_", "a-jilted-bride-for-the-battle-scarred-duke", "This book completely swept me away. … The romance is tender, mature, and beautifully developed."),
]
HOME_QUOTES = [
    ("@the.data.reader", "a-fiery-widow-for-the-cold-duke", "The dialogue is a TREAT. … Their marriage of convenience is gorgeous to watch evolve."),
    ("@steeped.in.pages", "the-rakish-viscounts-pretend-wife", "A snowed-in inn, a fake marriage, wonderful banter, and two characters I didn't want to leave behind."),
    ("@cartfullofbooks", "a-jilted-bride-for-the-battle-scarred-duke", "If you love Jane Eyre, Mimi Matthews, and Beauty & the Beast vibes here's your next read!"),
]
HOME_SHELF_ORDER = [CORE[2], CORE[1], CORE[0]] if len(CORE) == 3 else CORE


def home_header():
    """The home page carries the same ribbons, name and menu as every other page."""
    return site_header("")


def _home_quotes(quotes, extra=""):
    by_slug = {b["slug"]: b for b in BOOKS}
    figs = ""
    for name, slug, words in quotes:
        source = next(r for r in REVIEWS if r["name"] == name and r["book"] == slug)
        assert all(part.strip() in source["quote"] for part in words.split("…")), name
        figs += (f'<figure><blockquote>&#8220;{esc(words)}&#8221;</blockquote><figcaption><a href="{source["url"]}" target="_blank" rel="noopener">{esc(name)}</a>'
                 f' on {esc(by_slug[slug]["title"])}</figcaption></figure>\n')
    return f'<div class="hquotes {extra}">\n{figs}</div>'


def _home_book(b):
    tint, line = HOME_CARD.get(b["slug"], ("#efe6d4", ""))
    label = b["subtitle"].split(", ")[-1] if b.get("series") == "whitlock" else b["tropes"][0]
    audio = '<span class="hbk-a">Audio too</span>' if b.get("audiobook") else ""
    return f"""        <article class="hbk">
          <a class="hbk-c" style="background:{tint}" href="{b['slug']}/"><img src="covers/{b['slug']}.jpg" width="500" height="800" loading="lazy" decoding="async" alt="{cover_alt(b)}">{audio}</a>
          <div class="hbk-t">
            <p class="k">{esc(label)}</p>
            <h4><a href="{b['slug']}/">{esc(b['title'])}</a></h4>
            <p class="d">{esc(line or b['hook'])}</p>
            <div class="hbb"><a class="btn btn-primary" href="{b['buy']}">{"Pre-order" if b.get("preorder") else "Buy"}</a><a class="see" href="{b['slug']}/">See details</a></div>
          </div>
        </article>"""


def _home_shelf(ident, title, sub, books):
    if not books:
        return ""
    cards = "\n".join(_home_book(b) for b in books)
    return f"""      <div class="hshelf" id="{ident}">
      <h3>{title}</h3>
      <p>{sub}</p>
      <div class="hbooks">
{cards}
      </div>
      </div>"""


def _home_set(slug, name, desc, bundle):
    return f"""        <article class="hs">
          <a href="{slug}/"><img src="thumbs/{slug}.jpg" width="1000" height="1000" loading="lazy" decoding="async" alt="{esc(name)}"></a>
          <div>
            <h3>{esc(name)}</h3>
            <p>{desc}</p>
            <div class="hbb"><a class="btn btn-primary" href="{bundle}">Buy the set</a><a class="see" href="{slug}/">See details</a></div>
          </div>
        </article>"""


def home_feature():
    wall = "\n".join(
        f'        <a href="{b["slug"]}/"><img src="covers/small/{b["slug"]}.jpg" width="300" height="480" alt="{cover_alt(b)}"></a>'
        for b in HOME_SHELF_ORDER + HOLLY + WHIT)
    return f"""  <section class="hhero" id="top" aria-labelledby="home-title">
    <img src="home-images/ballroom.jpg" width="1280" height="775" alt="">
    <div class="hw">
      <p class="hset">{TWELVE_NAME}</p>
      <h1 id="home-title">Love <em>clean</em> Regency romance? Take all twelve home.</h1>
      <p class="hlead">A scarred duke, a cold duke and a duke who has banned Christmas. Add a rakish viscount, a few officers and the women who see straight through them, and that is your winter reading.</p>
      <div class="hwall">
{wall}
      </div>
      <p class="hprice">${TWELVE_PRICE:.2f}</p>
      <p class="hwas">All twelve books, <s>${TWELVE_FULL:.2f}</s> bought singly. Save {TWELVE_SAVE}%.</p>
      <a class="hgold" href="{TWELVE_BUNDLE}">Get all twelve books</a>
      <p class="hmore"><a href="#books">Or browse the books one by one</a></p>
      <p class="hero-trust">Instant download. Reads on Kindle, Kobo, iPad or phone. <a href="{POLICY_SLUG}/">14-day refund</a>.</p>
    </div>
  </section>"""


def home_body():
    sets = "\n".join([
        _home_set(WHIT_SLUG, "The Whitlock Brothers", f"Six winter romances for ${WHIT_PRICE:.2f}", WHIT_BUNDLE),
        _home_set(ALL_SLUG, "The Titled Gentlemen Collection", f"Three Regency romances and three winter novellas for ${ALL_PRICE:.2f}", ALL_BUNDLE)])
    rakish = CORE[0]
    tropes = "".join(f"<li>{t}</li>" for t in ("Grumpy duke", "Fake betrothal", "Second chance", "Scarred hero", "Married strangers", "Governess heroine"))
    return f"""  <section class="hsec" aria-label="What readers say">
    <div class="hw">{_home_quotes(HOME_QUOTES_TOP, "big")}</div>
  </section>
  <section class="hsec htint" aria-labelledby="tease-title">
    <div class="hw htease">
      <div>
        <h2 id="tease-title">Somebody is always snowed in</h2>
        <p>A governess climbs the stairs of a coaching inn and finds a viscount asleep in her bed. A bluestocking is shut in a duke's library with a stranger who knows too much about the missing books.</p>
        <p>At Averley the lanes have closed, a cartload of holly has got in anyway, and the duke's brothers are taking sides.</p>
        <ul class="htropes">{tropes}</ul>
      </div>
      <img src="home-images/duke-and-merry.jpg" width="800" height="829" loading="lazy" decoding="async" alt="The Duke of Averley eyes a sprig of mistletoe while Miss Merry Quince, arms full of holly, smiles beside him with a pug at her feet">
    </div>
  </section>
  <section class="hsec" id="books" aria-labelledby="books-title">
    <div class="hw">
      <h2 id="books-title">Meet the books</h2>
      <p class="sub">Every ebook is ${float(rakish['price']):.2f} on its own.</p>
{_home_shelf("regency", "Regency romances", "Two dukes who have shut the world out, and one viscount who should have locked his door.", HOME_SHELF_ORDER)}
{_home_shelf("holly", "Hollybourne novellas", "Three love stories from one snowbound Yorkshire village.", HOLLY)}
{_home_shelf("whitlock", "The Whitlock Brothers", "Three brothers at Averley, then three of the captain's friends.", WHIT)}
    </div>
  </section>
  <section class="hpull" aria-label="From the books">
    <p class="q">{esc(rakish['hook'])}</p>
    <p><a href="{rakish['slug']}/">{esc(rakish['title'])}</a></p>
  </section>
  <section class="hsec" id="reviews" aria-labelledby="reviews-title">
    <div class="hw">
      <h2 id="reviews-title" style="margin-bottom:34px">What readers say about Emma's books</h2>
      {_home_quotes(HOME_QUOTES)}
    </div>
  </section>
  <section class="hsec htint" id="offer" aria-labelledby="offer-title">
    <div class="hw hoffer">
      <h2 id="offer-title">All twelve books in one set</h2>
      <p class="hprice">${TWELVE_PRICE:.2f}</p>
      <p class="hwas"><s>${TWELVE_FULL:.2f}</s> Save {TWELVE_SAVE}%, about ${TWELVE_PRICE / len(TWELVE):.2f} a book</p>
      <ul>
        <li>Three Regency romances, three Hollybourne novellas and six Whitlock Brothers books</li>
        <li>EPUB and PDF, sent to your email straight away</li>
        <li>Clean and closed door, with a happy ending every time</li>
        <li>Less than the price of six bought singly</li>
      </ul>
      <a class="btn btn-green" href="{TWELVE_BUNDLE}">Buy now and start reading</a>
      <p class="fine">Pay by card or PayPal through Gumroad. <a href="{TWELVE_SLUG}/">See what's inside</a></p>
    </div>
  </section>
  <section class="hsec" id="sets" aria-labelledby="sets-title">
    <div class="hw">
      <h2 id="sets-title">Prefer six at a time?</h2>
      <div class="hsets">
{sets}
      </div>
    </div>
  </section>"""


HOME_GUIDE_LINKS = [
    ("regency-romance-quiz/", "Quiz: which Regency hero should you marry?"),
    ("regency-name-generator/", "Regency name generator"),
    ("books-in-order/", "Emma Velott books in order"),
    ("clean-christmas-regency-romance/", "Clean Christmas Regency romance"),
    ("sweet-historical-romance-books/", "Best clean historical romance books"),
    ("clean-romance-books-like-bridgerton/", "Clean books like Bridgerton"),
]


def home_guides():
    links = "".join(f'<a href="{h}">{t}</a>' for h, t in HOME_GUIDE_LINKS)
    return f"""  <section class="hsec" id="guides" aria-labelledby="guides-title">
    <div class="hw">
      <h2 id="guides-title">Reading guides</h2>
      <p class="sub">Not sure where to start? These might help. <a href="reading-guides/">See all the guides</a>, or choose <a href="clean-romance-books-for-valentines-day/">a clean romance for Valentine's Day</a>.</p>
      <div class="hguides">{links}</div>
    </div>
  </section>"""


ABOUT_SLUG = "about"


def build_about_page():
    body = open("about.html", encoding="utf-8").read()
    desc = "About Emma Velott, an independent author of clean Regency romance, and why her ebooks are sold direct to readers."
    about_ld = {"@context": "https://schema.org", "@type": "ProfilePage", "url": f"{SITE}/{ABOUT_SLUG}/",
                "mainEntity": {"@type": "Person", "@id": SITE + "/#emma", "name": "Emma Velott", "url": SITE + "/",
                               "jobTitle": "Author", "knowsAbout": ["Regency romance", "Clean romance", "Christmas romance"],
                               "sameAs": [GOODREADS, "https://www.instagram.com/emmavelott/", FACEBOOK, PINTEREST]}}
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>About Emma Velott | Clean Regency Romance Author</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{SITE}/{ABOUT_SLUG}/">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Emma Velott">
<meta property="og:title" content="About Emma Velott">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{SITE}/{ABOUT_SLUG}/">
{head_assets('../')}
<script type="application/ld+json">{json.dumps(about_ld, ensure_ascii=False)}</script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
{site_header('../')}
<main id="main">
{body}
</main>
{site_footer('../')}
</body>
</html>
"""


def build_home():
    s = open("index.html", encoding="utf-8").read()
    covers = "\n".join(
        f'        <a href="{b["slug"]}/"><img src="covers/{b["slug"]}.jpg" width="500" height="800" '
        f'{PRIORITY if i == 0 else ""}alt="{cover_alt(b)}"></a>'
        for i, b in enumerate(WHIT[:3] or CORE)
    )
    cards = buy_tiles(WHIT + CORE + HOLLY) + """
      <p class="cover-row-cta"><a class="btn btn-primary" href="books/">See all the books</a></p>"""
    hq = next((r for r in REVIEWS if r["name"] == "@readwithamy84"), None)
    hero_quote = (f'\n        <p class="hero-quote">&#8220;{esc(hq["quote"])}&#8221; <span>{esc(hq["name"])}, on {esc(next(x["title"] for x in BOOKS if x["slug"] == hq["book"]))}</span></p>' if hq else "")
    hero_ctas = f"""        <div class="ctas">
          <a class="btn btn-primary" href="{WHIT_BUNDLE}">Get the Christmas series</a>
          <a class="btn btn-green" href="#books">Browse all {len(BOOKS)} books</a>
        </div>
        <p class="note">Six new Christmas ebooks for ${WHIT_PRICE:.2f}, or any single book for $5.99.</p>{hero_quote}
        <p class="hero-trust">Instant download &#183; Reads on Kindle &#183; <a href="{POLICY_SLUG}/">14-day refund</a></p>"""
    reviews = ""
    if REVIEWS:
        reviews = f"""  <section class="section" id="reviews" aria-labelledby="reviews-title">
    <div class="wrap">
      <div class="section-head">
        <h2 id="reviews-title">What readers are saying</h2>
        <p>Kind words from readers on Instagram and beyond.</p>
      </div>
      <div class="reviews">
{review_cards(set_review_pool("", {b["slug"] for b in BOOKS}, 6), show_book=True)}
      </div>
    </div>
  </section>"""
    schema = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "WebSite", "@id": SITE + "/#site", "name": "Emma Velott", "url": SITE + "/"},
            {"@type": "Person", "@id": SITE + "/#emma", "name": "Emma Velott", "url": SITE + "/",
             "jobTitle": "Author", "knowsAbout": ["Regency romance", "Clean romance", "Historical romance"],
             "description": "Emma Velott writes clean Regency and Christmas historical romance with wounded hearts, witty banter and hard-won happily-ever-afters, sold direct as DRM-free ebooks.",
             "sameAs": [GOODREADS, "https://www.instagram.com/emmavelott/", FACEBOOK, PINTEREST]},
            {"@type": "ItemList", "name": "Books by Emma Velott", "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "url": f"{SITE}/{b['slug']}/", "name": b["title"]}
                for i, b in enumerate(BOOKS)]},
            {"@type": "FAQPage", "mainEntity": [
                {"@type": "Question", "name": "Can I read it on my Kindle?",
                 "acceptedAnswer": {"@type": "Answer", "text": "Yes. Use Amazon's free Send to Kindle service to add the EPUB to your Kindle library."}},
                {"@type": "Question", "name": "Can I buy from the UK?",
                 "acceptedAnswer": {"@type": "Answer", "text": "Yes. Prices are in US dollars and your bank or card converts them automatically."}},
                {"@type": "Question", "name": "The email hasn't arrived. What now?",
                 "acceptedAnswer": {"@type": "Answer", "text": "Check your spam or promotions folder, or use the 'Already bought this? Get your download link' option on the book's Gumroad page."}}]},
        ],
    }
    for marker, value in {
        "<!-- HEAD_ASSETS -->": head_assets("") + "\n" + HOME_CSS,
        "<!-- HOME_SCHEMA -->": f'<script type="application/ld+json">{json.dumps(schema, ensure_ascii=False)}</script>',
        "<!-- HEADER -->": home_header(),
        "<!-- FOOTER -->": site_footer(""),
        "<!-- HOME_FEATURE -->": home_feature(),
        "<!-- HOME_BODY -->": home_body(),
        "<!-- HOME_GUIDES -->": home_guides(),
        "<!-- STICKY -->": "",
        "<!-- NEWSLETTER -->": signup_box("home", "", extra_class="band"),
    }.items():
        assert marker in s, marker
        s = s.replace(marker, value)
    return s


# ---------- book pages ----------

def build_book(b):
    offer_attr = ' data-offer="6-12"' if b["slug"] in OFFER_6_12 else ""
    url = f"{SITE}/{b['slug']}/"
    img = f"{SITE}/covers/{b['slug']}.jpg"
    in_holly = b.get("series") == "hollybourne"
    in_whit = b.get("series") == "whitlock"
    pool = HOLLY if in_holly else WHIT if in_whit else CORE
    others = [o for o in pool if o["slug"] != b["slug"]]
    more_title = "The other Hollybourne Christmas Novellas" if in_holly else "The other Whitlock Brothers romances" if in_whit else "More clean Regency romance from Emma Velott"
    crumb_mid = (f'<a href="../{HOLLY_SLUG}/">Hollybourne Christmas Novellas</a>' if in_holly else '<a href="../books/">Books</a>')
    series_fact = ('\n          <li><strong>Series</strong><a href="../' + HOLLY_SLUG + '/">' + HOLLY_NAME + '</a>. Each novella stands alone, so read them in any order.</li>') if in_holly else ""
    offer = holly_offer_line("../") if in_holly else whit_offer_line("../") if in_whit else ""
    if in_whit:
        crumb_mid = f'<a href="../{WHIT_SLUG}/">The Whitlock Brothers</a>'
        series_fact = ('\n          <li><strong>Series</strong><a href="../' + WHIT_SLUG + '/">The Whitlock Brothers</a>, ' + b["subtitle"].split(", ")[-1] + ' of six. Each book has its own couple and its own happily ever after.</li>')
    more_cta = (f'\n      <p style="text-align:center;margin-top:26px"><a class="btn btn-primary" href="{HOLLY_BUNDLE}">{"Pre-order" if HOLLY_PREORDER else "Get"} all three for ${HOLLY_PRICE:.2f}</a></p>' if in_holly else "")
    if in_whit:
        more_cta = f'\n      <p style="text-align:center;margin-top:26px"><a class="btn btn-primary" href="{WHIT_BUNDLE}">Get all six for ${WHIT_PRICE:.2f}</a></p>'
    length = "Novella" if b["kind"] == "novella" else "Full-length novel"
    reviews = [r for r in REVIEWS if r["book"] == b["slug"]]
    ld = {
        "@context": "https://schema.org",
        "@graph": [
            product_node(
                url, b["title"], " ".join(b["blurb"]), [img, f"{SITE}/thumbs/{b['slug']}.jpg"], b["sku"], b["price"], b["buy"],
                preorder=b.get("preorder", False),
                alternativeHeadline=b["subtitle"],
                genre=["Regency romance", "Historical romance", "Clean romance"],
                keywords=", ".join(["clean Regency romance", "closed-door romance"] + [t.lower() for t in b["tropes"]]),
                datePublished=b.get("date", "2026-08"),
                publisher={"@type": "Person", "name": "Emma Velott"},
                **({"sameAs": [b["kobo"]]} if b.get("kobo") else {}),
            ),
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
                    {"@type": "ListItem", "position": 2, "name": "Books", "item": SITE + "/books/"},
                    {"@type": "ListItem", "position": 3, "name": b["title"], "item": url},
                ],
            },
        ],
    }
    blurb = "\n".join(f"          <p>{esc(p)}</p>" for p in b["blurb"])
    review_block = ""
    if reviews:
        extra_reviews = f"""      <details class="more-reviews"><summary>Show {len(reviews) - 6} more</summary>
      <div class="reviews">
{review_cards(reviews[6:], show_book=False)}
      </div></details>""" if len(reviews) > 6 else ""
        if b["slug"] in GOODREADS_BOOKS:
            extra_reviews += f'\n      <p class="review-all"><a href="https://www.goodreads.com/book/show/{GOODREADS_BOOKS[b["slug"]]}" target="_blank" rel="noopener">See every review on Goodreads</a></p>'
        review_block = f"""  <section class="section" aria-labelledby="rev-title">
    <div class="wrap">
      <div class="section-head"><h2 id="rev-title">What readers are saying</h2></div>
      <div class="reviews">
{review_cards(reviews[:6], show_book=False)}
      </div>
{extra_reviews}
    </div>
  </section>"""
    more = "\n".join(
        f"""        <article class="mini">
          <a href="../{o['slug']}/"><img src="../covers/{o['slug']}.jpg" width="500" height="800" loading="lazy" alt="{cover_alt(o)}"></a>
          <div>
            <h3><a href="../{o['slug']}/">{esc(o['title'])}</a></h3>
            <p>{esc(o['hook'])}</p>
            <a class="more-link" href="../{o['slug']}/">See the book</a>
          </div>
        </article>"""
        for o in others
    )
    t = esc(page_title(b))
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{t}</title>
<meta name="description" content="{esc(b['meta'])}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="product">
<meta property="product:price:amount" content="{float(b['price']):.2f}">
<meta property="product:price:currency" content="USD">
<meta property="og:availability" content="instock">
<meta property="og:site_name" content="Emma Velott">
<meta property="og:title" content="{t}">
<meta property="og:description" content="{esc(b['meta'])}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{img}">
<meta property="og:image:alt" content="{cover_alt(b)}">
<meta property="book:author" content="Emma Velott">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{t}">
<meta name="twitter:description" content="{esc(b['meta'])}">
<meta name="twitter:image" content="{img}">
{head_assets('../')}
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head>
<body{offer_attr}>
<a class="skip" href="#main">Skip to content</a>
{site_header('../')}
<main id="main">
  <div class="wrap">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="../">Home</a><span>&#8250;</span>{crumb_mid}<span>&#8250;</span>{esc(b['title'])}</nav>
  </div>
  <article class="bp">
    <div class="wrap bp-grid">
      <div class="bp-cover"><img src="../covers/{b['slug']}.jpg" width="500" height="800" fetchpriority="high" alt="{cover_alt(b)}"></div>
      <div>
        <span class="kicker">{esc(b['kicker'])}</span>
        <h1>{esc(b['title'])}</h1>
        <p class="subtitle">{esc(b['subtitle'])} by Emma Velott</p>
        <p class="tropes">{tropes_html(b['tropes'])}</p>
        {buy_row(b, stores=True).replace(KOBO_WHAT, "")}
        <p class="reads-on">Reads on Kindle, Kobo, iPhone, iPad and Android. <a href="../{KOBO_GUIDE_SLUG}/#which">See how</a></p>
        {offer}
        {sample_link(b)}
        {audio_block(b)}
        <p class="small">Secure checkout through Gumroad. {'Your book is emailed to you on 5 December 2026.' if b.get('preorder') else 'Your download link is emailed to you straight away.'} {TAX_NOTE}</p>
        <p class="hook">{esc(b['hook'])}</p>
        <div class="bp-blurb">
{blurb}
        </div>
        <ul class="facts">
          <li><strong>Length</strong>{esc(b.get('length') or length)}</li>
          <li><strong>Published</strong>{esc(b.get('published', ''))}, ebook, published by Emma Velott</li>{series_fact}
          <li><strong>Heat level</strong>Clean and closed-door</li>
          <li><strong>Ending</strong>Happily ever after</li>
          <li><strong>Formats</strong>EPUB and PDF, DRM free. Reads on Kindle with Send to Kindle{'. Also available as an audiobook' if b.get('audiobook') else ''}</li>
        </ul>
        <div class="howmini">
          <h2>How buying works</h2>
          <ol>
            <li>Press "{'Pre-order the ebook' if b.get('preorder') else 'Buy the ebook'}" and pay at Gumroad's secure checkout. No account needed.</li>
            <li>{'Your book is emailed to you on 5 December 2026.' if b.get('preorder') else 'Your download link arrives by email right away.'}</li>
            <li>Read the EPUB on Kindle (with Send to Kindle), Kobo, Apple Books or your phone.</li>
          </ol>
          <p class="small" style="margin-top:10px"><a href="../#how">More questions answered</a></p>
        </div>
      </div>
    </div>
  </article>
{review_block}
{guide_links_for(b)}
  <section class="section" style="padding-top:8px">
    <div class="wrap narrow">
      {signup_box(b["slug"][:12], "../")}
    </div>
  </section>
  <section class="section tinted" aria-labelledby="more-title">
    <div class="wrap">
      <div class="section-head"><h2 id="more-title">{more_title}</h2></div>
      <div class="more-grid">
{more}
      </div>{more_cta}
    </div>
  </section>
</main>
{sticky_buy(esc(b['title']), b['price'], b['buy'], 'Pre-order the ebook' if b.get('preorder') else 'Buy the ebook', b.get('list', ''))}
{site_footer('../')}
</body>
</html>
"""


DUKE_SLUG = "clean-duke-romance-books"


DUKE_FAQ = [
    ("What is a good clean duke romance to start with?",
     "A Jilted Bride for the Battle-Scarred Duke is a slow-burn scarred duke romance, and A Fiery Widow for the Cold Duke is a grumpy duke marriage of convenience. Both are clean and closed door, with a happily-ever-after."),
    ("Are there clean duke romances set at Christmas?",
     "Yes. The Duke Hates Christmas is a grumpy duke Christmas romance, and Twelve Nights to Trust a Duke is a Hollybourne Christmas novella with a hidden identity and a snowbound library."),
    ("Is a clean duke romance the same as a sweet romance?",
     "Mostly. Readers use the words loosely, but both mean there are no explicit scenes. Emma's books keep everything behind closed doors."),
    ("Can I read these on a Kindle?",
     "Yes. Each ebook comes as an EPUB and a PDF, and Amazon's free Send to Kindle service adds the EPUB to your Kindle library."),
]


def build_duke_page():
    """Landing page for searches like 'clean duke romance books'."""
    url = f"{SITE}/{DUKE_SLUG}/"
    dukes = [b for b in BOOKS if b.get("duke")]
    others = [b for b in BOOKS if not b.get("duke")]

    def card(b):
        return f"""      <article class="book">
        <div class="frame"><a href="../{b['slug']}/"><img src="../covers/{b['slug']}.jpg" width="500" height="800" loading="lazy" alt="{cover_alt(b)}"></a></div>
        <div>
          <span class="kicker">{esc(b['kicker'])}</span>
          <h3><a href="../{b['slug']}/">{esc(b['title'])}</a></h3>
          <p class="subtitle">{esc(b['subtitle'])}</p>
          <p class="tropes">{tropes_html(b['tropes'])}</p>
          <p class="blurb">{esc(b['short'])}</p>
          {buy_row(b, chr(10) + '            <a class="more-link" href="../' + b['slug'] + '/">Read more about this book</a>')}
        </div>
      </article>"""

    title = "Clean Duke Romance Books | Regency Romances by Emma Velott"
    desc = "Clean Regency duke romance books with grumpy dukes, scarred dukes and happily-ever-afters. Closed-door historical romance ebooks by Emma Velott."
    ld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "CollectionPage", "name": "Clean Duke Romance Books", "url": url, "description": desc,
             "about": "Clean Regency duke romance",
             "mainEntity": {"@type": "ItemList", "itemListElement": [
                 {"@type": "ListItem", "position": i + 1, "url": f"{SITE}/{b['slug']}/", "name": b["title"]}
                 for i, b in enumerate(dukes)]}},
            {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
                {"@type": "ListItem", "position": 2, "name": "Clean Duke Romance Books", "item": url}]},
            {"@type": "FAQPage", "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in DUKE_FAQ]},
        ],
    }
    also = ""
    if others:
        also = f"""  <section class="section tinted" aria-labelledby="also-title">
    <div class="wrap">
      <div class="section-head">
        <h2 id="also-title">Not a duke, but you'll forgive him</h2>
        <p>A clean Regency novella with a rakish viscount, for when you want a shorter read.</p>
      </div>
{chr(10).join(card(b) for b in others)}
    </div>
  </section>"""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Emma Velott">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}/covers/{dukes[0]['slug']}.jpg">
<meta name="twitter:card" content="summary_large_image">
{head_assets('../')}
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
{site_header('../')}
<main id="main">
  <div class="wrap">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="../">Home</a><span>&#8250;</span>Clean Duke Romance Books</nav>
  </div>
  <section class="section" style="padding-top:36px" aria-labelledby="duke-title">
    <div class="wrap">
      <div class="section-head">
        <span class="kicker">Regency romance by Emma Velott</span>
        <h1 id="duke-title" style="font-size:clamp(36px,4.6vw,52px)">Clean Duke Romance Books</h1>
        <p>Grumpy dukes, scarred dukes and the women who refuse to be frightened of them. Every one is a clean, closed-door Regency romance with a happily-ever-after, so you get all the longing and none of the explicit scenes.</p>
      </div>
{chr(10).join(card(b) for b in dukes)}
    </div>
  </section>
{also}
  <section class="section" aria-labelledby="what-title">
    <div class="wrap narrow">
      <h2 id="what-title" style="font-size:32px;margin-bottom:14px">What is a clean duke romance?</h2>
      <p>A clean duke romance is a love story set among the English aristocracy, usually in the Regency era of the early 1800s, where the hero is a duke and the romance stays behind closed doors. The tension comes from glances, arguments, arrangements and slow-growing trust rather than explicit scenes. Expect grand country houses, marriages of convenience, wounded or guarded dukes and heroines with more spirit than their circumstances allow.</p>
      <p>If you enjoy Bridgerton-style settings but prefer your romance sweet and swoony, these books are written for you.</p>
    </div>
  </section>
  <section class="section tinted" aria-labelledby="types-title">
    <div class="wrap narrow">
      <h2 id="types-title" style="font-size:32px;margin-bottom:14px">Which kind of duke are you in the mood for?</h2>
      <p><strong>The grumpy duke.</strong> Silent at breakfast, rude to callers and quietly undone by a heroine who refuses to be frightened of him. Start with <a href="../a-fiery-widow-for-the-cold-duke/">A Fiery Widow for the Cold Duke</a> or read the <a href="../grumpy-duke-romance-books/">grumpy duke reading guide</a>.</p>
      <p><strong>The scarred duke.</strong> Home from war, hiding from society and convinced nobody could look at him twice. <a href="../a-jilted-bride-for-the-battle-scarred-duke/">A Jilted Bride for the Battle-Scarred Duke</a> is the one to read, and the <a href="../scarred-hero-romance-books/">scarred hero guide</a> has more.</p>
      <p><strong>The Christmas duke.</strong> A man who has banned the season from his house, and the woman who arrives with a cartload of holly to change his mind. That is <a href="../the-duke-hates-christmas/">The Duke Hates Christmas</a>, Book One of The Whitlock Brothers. For a snowed-in library and a scarred stranger who goes quiet whenever the duke is mentioned, try <a href="../twelve-nights-to-trust-a-duke/">Twelve Nights to Trust a Duke</a>.</p>
      <p><strong>The duke in a marriage of convenience.</strong> An arrangement made for sensible reasons that refuses to stay sensible. See the <a href="../marriage-of-convenience-regency-romance/">marriage of convenience guide</a>.</p>
    </div>
  </section>
  <section class="section" aria-labelledby="dfaq-title">
    <div class="wrap narrow">
      <h2 id="dfaq-title" style="font-size:32px;margin-bottom:14px">Questions</h2>
      <div class="faq">
{chr(10).join(f'        <details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>' for q, a in DUKE_FAQ)}
      </div>
      <p style="margin-top:22px"><a class="btn btn-primary" href="../#how">How buying direct works</a></p>
    </div>
  </section>
  <section class="section" style="padding-top:0">
    <div class="wrap narrow">
      {signup_box("duke", "../")}
    </div>
  </section>
</main>
{site_footer('../')}
</body>
</html>
"""


XMAS_SLUG = "clean-christmas-regency-romance"

UPCOMING_XMAS = [
    {
        "skip_if_holly": True,
        "title": "The Hollybourne Christmas Novellas",
        "kind": "Three linked clean Christmas novellas",
        "text": "One Yorkshire dale village, from Christmas 1815 to Twelfth Night 1816. Light-hearted, full of banter and closed door, with a happily-ever-after in every one.",
        "list": [
            "Twelve Days to Keep an Earl",
            "Twelve Nights to Trust a Duke",
            "Twelve Days to Teach a Marquess",
        ],
    },
]


XMAS_OTHERS = [
    ("A Yuletide Regency", "Regina Scott, Sarah M. Eden and others",
     "Six sweet Regency Christmas novellas in one anthology, all clean, with mistletoe in plentiful supply."),
    ("A Country Christmas", "Josi S. Kilpack, Carla Kelly and Jennifer Moore",
     "Three clean Regency Christmas novellas from the Timeless Regency Collection."),
    ("Carla Kelly's Christmas Collection", "Carla Kelly",
     "Gentle, warm-hearted Regency Christmas stories from one of the most beloved names in traditional Regency romance."),
    ("Christmas Beau", "Mary Balogh",
     "A traditional Regency from Balogh's early years, with a hero out for revenge and a Christmas house party that has other ideas."),
    ("An Ivy Hill Christmas", "Julie Klassen",
     "A cosy, clean Christmas novel in Klassen's Ivy Hill village, ideal if you like a gentle faith element."),
    ("A Holiday by Gaslight", "Mimi Matthews",
     "A clean Victorian Christmas romance, for when you fancy a few more decades of history and a lot more gaslight."),
]

XMAS_FAQ = [
    ("What is a clean Christmas Regency romance?",
     "A love story set in Regency England, roughly 1811 to 1820, that takes place over the Christmas season and keeps everything behind closed doors. Expect snow, house parties, Twelfth Night balls and a happily-ever-after."),
    ("What are the best short Christmas Regency romances?",
     "Novellas suit the season well. Emma Velott's Hollybourne Christmas Novellas and the six Whitlock Brothers books are all clean Christmas novellas, and anthologies like A Yuletide Regency collect several short stories in one book."),
    ("Do I need to read the Whitlock Brothers books in order?",
     "Each book has its own couple and its own happily-ever-after, so they can be read alone. Reading them in order lets you follow the family and the gossip sheet that runs through the series."),
    ("Can I read Emma Velott's Christmas books on a Kindle?",
     "Yes. Each ebook comes as an EPUB and a PDF, and Amazon's free Send to Kindle service adds the EPUB to your Kindle library."),
]


def build_xmas_page():
    from urllib.parse import quote_plus as _qp
    """Seasonal landing page for 'clean Christmas Regency romance' searches."""
    url = f"{SITE}/{XMAS_SLUG}/"
    title = "Clean Christmas Regency Romance Books and Novellas"
    desc = "Clean Christmas Regency romance books and novellas, from snowbound dukes to Twelfth Night in Yorkshire, plus sweet holiday Regency anthologies by other authors."
    rakish = next(b for b in BOOKS if b["slug"] == "the-rakish-viscounts-pretend-wife")

    upcoming = []
    holly_block = ""
    if HOLLY:
        holly_block = holly_feature("../", ident="hollybourne") + f"""
  <section class="section" style="padding-top:20px" aria-label="{HOLLY_NAME}">
    <div class="wrap">
{chr(10).join(book_card(b, "../", tropes=4) for b in HOLLY)}
    </div>
  </section>"""
    if WHIT:
        holly_block += "\n" + whit_feature("../") + f"""
  <section class="section" style="padding-top:20px" aria-label="The Whitlock Brothers">
    <div class="wrap">
{chr(10).join(book_card(b, "../", tropes=4) for b in WHIT)}
    </div>
  </section>"""
    for u in UPCOMING_XMAS:
        if HOLLY and u.get("skip_if_holly"):
            continue
        items = ""
        if u.get("list"):
            items = "<ul class=\"xlist\">" + "".join(f"<li><em>{esc(t)}</em></li>" for t in u["list"]) + "</ul>"
        upcoming.append(f"""      <article class="xcard">
        <span class="kicker">Coming soon</span>
        <h3>{esc(u['title'])}</h3>
        <p class="subtitle">{esc(u['kind'])}</p>
        <p>{esc(u['text'])}</p>
        {items}
      </article>""")


    ld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "CollectionPage", "name": "Clean Christmas Regency Romance Books", "url": url, "description": desc,
             "dateModified": TODAY, "author": {"@id": SITE + "/#emma"}},
            {"@type": "FAQPage", "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in XMAS_FAQ]},
            {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
                {"@type": "ListItem", "position": 2, "name": "Clean Christmas Regency Romance", "item": url}]},
        ],
    }
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Emma Velott">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}/covers/{(HOLLY[0] if HOLLY else rakish)['slug']}.jpg">
<meta name="twitter:card" content="summary_large_image">
{head_assets('../')}
<style>
.xgrid{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:28px}}
.xcard{{background:var(--card);border-radius:8px;padding:30px 32px}}
.xcard h3{{font-size:28px;margin:0 0 4px}}
.xcard p{{margin:0 0 10px}}
.xlist{{margin:6px 0 0;padding-left:20px}}
.xlist li{{margin:0 0 4px}}
.xmore li{{margin:0 0 12px}}
.xpick{{background:var(--card);border-radius:10px;padding:24px 28px;max-width:46em;margin:28px auto 0}}
.xpick h2{{font-size:26px;margin:0 0 10px}}
.xpick p{{margin:0 0 10px}}
@media (max-width:760px){{.xgrid{{grid-template-columns:1fr}}}}
</style>
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
{site_header('../')}
<main id="main">
  <div class="wrap">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="../">Home</a><span>&#8250;</span>Clean Christmas Regency Romance</nav>
  </div>
  <section class="section" style="padding-top:36px" aria-labelledby="x-title">
    <div class="wrap">
      <div class="section-head">
        <span class="kicker">Updated this winter</span>
        <h1 id="x-title" style="font-size:clamp(36px,4.6vw,52px)">Clean Christmas Regency Romance Books</h1>
        <p>Candlelit drawing rooms, snow on the lanes and a duke who would very much prefer to skip the whole season. Emma's Christmas Regency romances are clean and closed-door, with all the longing of the season and a happily-ever-after by Twelfth Night.</p>
      </div>
      <div class="xpick">
        <h2>Which Christmas read is for you?</h2>
        <p><strong>Want a series to binge through December?</strong> <a href="../the-duke-hates-christmas/">The Whitlock Brothers</a> runs to six linked books, starting with a grumpy duke who has banned Christmas from his house. Each one is a full novella with its own couple.</p>
        <p><strong>Want something short and cosy?</strong> <a href="../{HOLLY_SLUG}/">The Hollybourne Christmas Novellas</a> are three quick reads set in one Yorkshire village between Christmas and Twelfth Night.</p>
        <p><strong>Want a particular trope?</strong> Try <a href="../the-rake-loves-christmas/">The Rake Loves Christmas</a> for a fake betrothal, <a href="../the-captain-comes-home-for-christmas/">The Captain Comes Home for Christmas</a> for a second chance, or <a href="../twelve-days-to-teach-a-marquess/">Twelve Days to Teach a Marquess</a> for a governess and a charming rake. Every book has a free first chapter.</p>
        <p><a href="../books-in-order/">See every book in reading order</a></p>
      </div>
    </div>
  </section>
{holly_block}
  <section class="section" style="padding-top:20px" aria-label="Reader list">
    <div class="wrap">
      {('<div class="xgrid">' + chr(10).join(upcoming) + '</div>') if upcoming else ''}
      <div style="margin-top:40px">
      {signup_box("xmas", "../", "Hear first about new books and reader gifts" if not upcoming else "Hear first when the Christmas books are out")}
      </div>
    </div>
  </section>
  <section class="section" aria-labelledby="more-x-title">
    <div class="wrap narrow">
      <h2 id="more-x-title" style="font-size:32px;margin-bottom:14px">More clean Christmas Regency romance to try</h2>
      <p>Once you've finished mine, and I do hope you'll finish mine first, these are the holiday Regency reads I'd point you to next. Each title links to Goodreads.</p>
      <ul class="xlist xmore">
{chr(10).join(f'        <li><a href="https://www.goodreads.com/search?q={_qp(t + " " + a)}" rel="noopener" target="_blank"><em>{esc(t)}</em></a> by {esc(a)}. {esc(n)}</li>' for t, a, n in XMAS_OTHERS)}
      </ul>
    </div>
  </section>
  <section class="section" style="padding-top:0" aria-labelledby="xfaq-title">
    <div class="wrap narrow">
      <h2 id="xfaq-title" style="font-size:32px;margin-bottom:14px">Questions</h2>
      <div class="faq">
{chr(10).join(f'        <details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>' for q, a in XMAS_FAQ)}
      </div>
    </div>
  </section>
  <section class="section tinted" aria-labelledby="now-title">
    <div class="wrap">
      <div class="section-head">
        <h2 id="now-title">A snowy winter read for right now</h2>
        <p>Not a Christmas story, but snowed in at a coaching inn with a rakish viscount is the perfect warm-up for the season.</p>
      </div>
      <article class="book">
        <div class="frame"><a href="../{rakish['slug']}/"><img src="../covers/{rakish['slug']}.jpg" width="500" height="800" loading="lazy" alt="{cover_alt(rakish)}"></a></div>
        <div>
          <span class="kicker">{esc(rakish['kicker'])}</span>
          <h3><a href="../{rakish['slug']}/">{esc(rakish['title'])}</a></h3>
          <p class="subtitle">{esc(rakish['subtitle'])}</p>
          <p class="tropes">{tropes_html(rakish['tropes'])}</p>
          <p class="blurb">{esc(rakish['short'])}</p>
          {buy_row(rakish, chr(10) + '            <a class="more-link" href="../' + rakish['slug'] + '/">Read more about this book</a>')}
        </div>
      </article>
      <p style="text-align:center;margin-top:20px"><a class="more-link" href="../{DUKE_SLUG}/">Or browse Emma's clean duke romances</a></p>
    </div>
  </section>
</main>
{site_footer('../')}
</body>
</html>
"""


# ---------- The Hollybourne Christmas Novellas (series + bundle page) ----------

HOLLY_PICKS = [
    ("twelve-days-to-keep-an-earl", "If you love a pretend courtship", "Old friends, a bargain under a yew tree and a whole village with opinions."),
    ("twelve-nights-to-trust-a-duke", "If you love a mystery with your romance", "A snowed-in library, a forged book and a stranger who is hiding something."),
    ("twelve-days-to-teach-a-marquess", "If you love a governess who takes no nonsense", "Twelve days of lessons for a marquess who has never once been serious."),
]

HOLLY_FAQ = [
    ("Do I need to read them in order?", "No. Each novella is a complete love story with its own happily ever after. They share a village and the same twelve days of Christmas, so characters wave at one another in passing, and you can start with whichever you like."),
    ("Are they clean?", "Yes. All three are clean and closed-door, with plenty of banter and longing and nothing you would blush to read on a train."),
    ("How long is each one?", "Each is a novella of about 35,000 words, which is an evening or two by the fire."),
    ("What do I get with the set?", "All three novellas as separate ebooks, each in EPUB and PDF, DRM free, for less than buying them one at a time."),
    ("Can I read them on my Kindle?", "Yes. Use Amazon's free Send to Kindle service to add the EPUB to your Kindle library."),
]


def build_holly_page():
    url = f"{SITE}/{HOLLY_SLUG}/"
    title = "The Hollybourne Christmas Novellas | Clean Regency Christmas Romance"
    desc = "Three clean Regency Christmas novellas by Emma Velott, set in one snowbound Yorkshire village. Read them in any order, or get all three together and save."
    by_slug = {b["slug"]: b for b in HOLLY}
    ld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "BookSeries", "@id": url + "#series", "name": HOLLY_NAME, "url": url, "description": desc,
             "author": AUTHOR,
             "genre": ["Regency romance", "Christmas romance", "Clean romance"],
             "hasPart": [{"@type": "Book", "name": b["title"], "url": f"{SITE}/{b['slug']}/"} for b in HOLLY]},
            product_node(url, HOLLY_NAME + ": all three novellas", desc,
                         [f"{SITE}/thumbs/{HOLLY_SLUG}.jpg"] + [f"{SITE}/covers/{b['slug']}.jpg" for b in HOLLY],
                         SET_SKU[HOLLY_SLUG], HOLLY_PRICE, HOLLY_BUNDLE, preorder=HOLLY_PREORDER,
                         genre=["Regency romance", "Christmas romance", "Clean romance"]),
            {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
                {"@type": "ListItem", "position": 2, "name": HOLLY_NAME, "item": url}]},
            {"@type": "FAQPage", "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in HOLLY_FAQ]},
        ],
    }
    picks = "\n".join(
        f"""        <a class="hb-pick" href="../{s}/">
          <img src="../covers/{s}.jpg" width="500" height="800" loading="lazy" alt="{cover_alt(by_slug[s])}">
          <strong>{esc(head)}</strong>
          <span>{esc(text)}</span>
          <em>{esc(by_slug[s]['title'])}</em>
        </a>"""
        for s, head, text in HOLLY_PICKS if s in by_slug)
    faq = "\n".join(f"        <details>\n          <summary>{esc(q)}</summary>\n          <p>{esc(a)}</p>\n        </details>" for q, a in HOLLY_FAQ)
    cta = "Pre-order all three" if HOLLY_PREORDER else "Get all three novellas"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Emma Velott">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}/thumbs/{HOLLY_SLUG}.jpg">
<meta name="twitter:card" content="summary_large_image">
{head_assets('../')}
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
{site_header('../')}
<main id="main">
  <div class="wrap">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="../">Home</a><span>&#8250;</span>{HOLLY_NAME}</nav>
  </div>
{holly_feature("../", h="h1", ident="set")}
  <section class="section" aria-labelledby="hb-books-title">
    <div class="wrap">
      <div class="section-head">
        <h2 id="hb-books-title">The three novellas</h2>
        <p>Buy one at ${HOLLY[0]['price']}, or all three together for ${HOLLY_PRICE:.2f}.</p>
      </div>
{chr(10).join(book_card(b, "../", tropes=4) for b in HOLLY)}
      <p style="text-align:center;margin-top:34px"><a class="btn btn-primary" href="{HOLLY_BUNDLE}">{cta} for ${HOLLY_PRICE:.2f}</a></p>
    </div>
  </section>
  <section class="section tinted" aria-labelledby="pick-title">
    <div class="wrap">
      <div class="section-head">
        <h2 id="pick-title">Which one first?</h2>
        <p>They happen over the same twelve days, in the same village, so there is no wrong place to begin.</p>
      </div>
      <div class="hb-picks">
{picks}
      </div>
    </div>
  </section>
  <section class="section" aria-labelledby="hb-faq-title">
    <div class="wrap">
      <div class="section-head"><h2 id="hb-faq-title">Good to know</h2></div>
      <div class="faq">
{faq}
      </div>
    </div>
  </section>
  <section class="section" style="padding-top:8px">
    <div class="wrap narrow">
      {signup_box("holly", "../")}
    </div>
  </section>
</main>
{sticky_buy(esc(HOLLY_NAME), f"{HOLLY_PRICE:.2f}", HOLLY_BUNDLE, cta, f"{HOLLY_FULL:.2f}")}
{site_footer('../')}
</body>
</html>
"""


# ---------- The Complete Emma Velott Collection (all six books, ad landing page) ----------

def build_set_page(slug, thumb, product_name, title, desc, kicker, h1, lead, cover_slugs, item_slugs, price, full, save,
                   bundle, cta, slogan, inside_lead, smaller, reviews_from, lean=False, offer_only=False):
    """Landing page for a Gumroad bundle (the six-book set or the three-book Collection).
    offer_only: covers do not link to the book pages and blurbs sit behind "Read more",
    so ad visitors stay on the offer."""
    url = f"{SITE}/{slug}/"
    by_slug = {b["slug"]: b for b in BOOKS}
    order = [by_slug[x] for x in cover_slugs if x in by_slug]
    ld = {"@context": "https://schema.org", "@graph": [
        product_node(url, product_name, desc, [f"{SITE}/thumbs/{thumb}.jpg"] + [f"{SITE}/covers/{b['slug']}.jpg" for b in order],
                     SET_SKU[slug], price, bundle, genre=["Regency romance", "Historical romance", "Clean romance"],
                     hasPart=[{"@type": "Book", "name": b["title"], "url": f"{SITE}/{b['slug']}/"} for b in order]),
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": product_name.split(":")[0], "item": url}]},
    ]}
    covers = "\n".join(f'        <a href="../{b["slug"]}/"><img src="../covers/{b["slug"]}.jpg" width="500" height="800" alt="{cover_alt(b)}"{" " + PRIORITY.strip() if i < 3 else ""}></a>' for i, b in enumerate(order))
    if offer_only:
        covers = re.sub(r"</?a\b[^>]*>", "", covers)
    buy = f"""<div class="all-buy">
          <span class="all-price"><s>${full:.2f}</s>${price:.2f}<b>Save {save}%</b></span>
          <a class="btn btn-primary all-cta" href="{bundle}">{cta}</a>
        </div>
        <p class="all-fine">Emailed to you straight away &#183; Reads on Kindle, Kobo, iPad and phone &#183; <a href="../{POLICY_SLUG}/">14-day refund</a><br>{TAX_NOTE}</p>"""
    items = "\n".join(
        f"""        <a class="all-item" href="../{b['slug']}/">
          <img src="../covers/{b['slug']}.jpg" width="500" height="800" loading="lazy" alt="">
          <span><strong>{esc(b['title'])}</strong><em>{esc(b['hook'].strip(chr(8220) + chr(8221)))}</em><small>{esc(" &#183; ".join(b['tropes'][:3])).replace("&amp;#183;", "&#183;")}</small></span>
        </a>""" for b in [by_slug[x] for x in item_slugs if x in by_slug])
    n_items = len([x for x in item_slugs if x in by_slug])
    n_books = {3: "three", 6: "six", 12: "twelve"}.get(n_items, str(n_items))
    pool = set_review_pool(slug, reviews_from, 6)
    reviews = review_cards(pool, show_book=True).replace(' about <a href="', ' about <a href="../')
    reviews_html = f"""  <section class="section tinted" aria-labelledby="all-reviews-title">
    <div class="wrap">
      <div class="section-head"><h2 id="all-reviews-title">What readers are saying</h2></div>
      <div class="reviews">
{reviews}
      </div>
    </div>
  </section>""" if pool else ""
    item_books = [by_slug[x] for x in item_slugs if x in by_slug]
    media_html = f"""<div class="pp-covers pp-n{len(order)}">
{covers}
        </div>"""
    blurb_tpls = ""
    if lean:
        def _sent(b):
            import re as _re
            first = b["blurb"][0] if isinstance(b["blurb"], list) else str(b["blurb"])
            parts = _re.findall(r"[^.!?]+[.!?]+[\u201d\"]?", first) or [first]
            return " ".join(p.strip() for p in parts[:3])
        slides = "\n".join(
            f'            <div class="gal-slide" data-cap="{esc(b["title"])}"><a class="big" href="../{b["slug"]}/"><img src="../covers/{b["slug"]}.jpg" width="500" height="800" loading="lazy" decoding="async" alt="{cover_alt(b)}"></a></div>'
            for b in item_books)
        if offer_only:
            slides = re.sub(r'<a class="big"[^>]*>', '<span class="big">', slides).replace("</a>", "</span>")
        def _blurb_html(b):
            paras = b["blurb"] if isinstance(b["blurb"], list) else [str(b["blurb"])]
            body = "".join(f"<p>{esc(x)}</p>" for x in paras)
            return (f'<h2 class="pb-title">{esc(b["title"])}</h2>'
                    f'<p class="pb-hook">{esc(b["hook"].strip(chr(8220) + chr(8221)))}</p>{body}'
                    + ("" if offer_only else f'<a class="pb-more" href="../{b["slug"]}/">See this book&#8217;s details</a>'))
        blurb_tpls = "\n".join(f'        <template class="pb-tpl">{_blurb_html(b)}</template>' for b in item_books)
        media_html = f"""<div class="gal" id="gal">
          <div class="gal-track" tabindex="0" aria-label="Book covers, swipe or use the arrows">
            <div class="gal-slide" data-cap="All {n_books} books in the set"><div class="pp-covers pp-n{len(order)}">
{covers}
            </div></div>
{slides}
          </div>
          <button class="gal-btn gal-prev" type="button" aria-label="Previous cover">&#8249;</button>
          <button class="gal-btn gal-next" type="button" aria-label="Next cover">&#8250;</button>
          <p class="gal-cap" aria-live="polite">All {n_books} books in the set</p>
          <div class="gal-dots" aria-hidden="true">{"<i></i>" * (len(item_books) + 1)}</div>
        </div>"""
        cards = "\n".join(
            f"""        <article class="cat-card">
          <a href="../{b['slug']}/"><img src="../covers/{b['slug']}.jpg" width="500" height="800" loading="lazy" decoding="async" alt="{cover_alt(b)}"></a>
          <div>
            <h3>{esc(b['title'])}</h3>
            <p class="cat-hook">{esc(b['hook'].strip(chr(8220) + chr(8221)))}</p>
            <p class="cat-tropes">{esc(" &#183; ".join(b['tropes'][:3])).replace("&amp;#183;", "&#183;")}</p>
            <p class="b">{esc(_sent(b))}</p>
          </div>
        </article>""" for b in item_books)
        if offer_only:
            cards = re.sub(r'<a href="[^"]*">(<img [^>]*>)</a>', r"\1", cards)
            cards = re.sub(r'<p class="b">(.*?)</p>', r'<details class="cat-more"><summary>Read more</summary><p class="b">\1</p></details>', cards, flags=re.S)
        inside_html = f"""  <section class="section cat-sec" aria-labelledby="all-inside-title">
    <div class="wrap">
      <div class="section-head"><h2 id="all-inside-title">The {n_books} books in this set</h2></div>
      <div class="cat{' cat-compact' if offer_only else ''}">
{cards}
      </div>
    </div>
  </section>
  <section class="section tinted" aria-labelledby="all-how-title">
    <div class="wrap narrow">
      <div class="section-head"><h2 id="all-how-title">How buying works</h2></div>
      <ol class="lean-steps">
        <li>Press "{cta}" and pay by card or PayPal. No account needed.</li>
        <li>Your books arrive by email straight away.</li>
        <li>Read them on your Kindle, Kobo, iPad or phone.</li>
      </ol>
      <div style="text-align:center;margin-top:34px">
        <a class="btn btn-primary all-cta" href="{bundle}">{cta}</a>
        <p class="all-fine">${price:.2f} &#183; <a href="../{POLICY_SLUG}/">14-day refund</a><br>{TAX_NOTE}</p>
      </div>
    </div>
  </section>"""
    else:
        inside_html = f"""  <section class="section" aria-labelledby="all-inside-title">
    <div class="wrap">
      <div class="section-head">
        <h2 id="all-inside-title">What is in the set</h2>
        <p>{inside_lead}</p>
      </div>
      <div class="all-list">
{items}
      </div>
      <div style="text-align:center;margin-top:40px">
        {buy}
      </div>
      <p class="all-smaller">{smaller}</p>
    </div>
  </section>
  <section class="section tinted" aria-labelledby="all-how-title">
    <div class="wrap narrow">
      <div class="section-head"><h2 id="all-how-title">How buying works</h2></div>
      <ol>
        <li>Press "{cta}" and pay at Gumroad's secure checkout. No account needed.</li>
        <li>Your download links arrive by email right away.</li>
        <li>Read the EPUBs on Kindle (with Send to Kindle), Kobo, Apple Books or your phone.</li>
      </ol>
    </div>
  </section>"""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="product">
<meta property="product:price:amount" content="{price:.2f}">
<meta property="product:price:currency" content="USD">
<meta property="og:availability" content="instock">
<meta property="og:site_name" content="Emma Velott">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}/thumbs/{thumb}.jpg">
<meta name="twitter:card" content="summary_large_image">
{head_assets('../')}
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
<style>
.all-hero{{padding:26px 0 60px}}
.pp-grid{{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:52px;align-items:start}}
.pp-media{{position:sticky;top:20px;background:linear-gradient(160deg,#3c5c4f,#263d33);border-radius:12px;padding:30px}}
.pp-covers{{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}}
.pp-covers img{{width:100%;height:auto;border-radius:2px 5px 5px 2px;box-shadow:0 14px 22px -10px rgba(0,0,0,.6)}}
.pp-info .kicker{{display:block;margin-bottom:10px}}
.pp-info h1{{font-size:clamp(28px,3.5vw,44px);margin:0 0 16px}}
.pp-info h1 em{{font-style:italic;font-weight:500;color:var(--green)}}
.pp-info .all-price{{margin:0 0 18px}}
.all-lead{{color:var(--ink-soft);margin:0 0 22px}}
.pp-points{{list-style:none;margin:22px 0 0;padding:0}}
.pp-points li{{position:relative;padding:5px 0 5px 28px;font-size:16.5px}}
.pp-points li::before{{content:"\\2713";position:absolute;left:2px;color:var(--claret);font-weight:700}}
.pp-info .all-cta{{display:block;text-align:center}}
.all-buy{{display:flex;flex-wrap:wrap;gap:16px 22px;align-items:center;justify-content:center}}
.all-price{{font-family:var(--display);font-size:38px;line-height:1}}
.all-price s{{font:400 18px var(--body);color:#9a9086;margin-right:8px}}
.all-price b{{display:inline-block;margin-left:10px;font:700 12.5px/1 var(--body);letter-spacing:.08em;text-transform:uppercase;background:var(--claret);color:#fbf0dc;padding:7px 10px;border-radius:20px;vertical-align:middle}}
.all-cta{{font-size:18px;padding:17px 34px}}
.all-fine{{font-size:14.5px;color:var(--ink-soft);margin:14px 0 0}}
.all-slogan{{font-family:var(--display);font-style:italic;font-size:19px;color:var(--claret);margin:16px 0 0}}
.all-list{{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:18px;max-width:1000px;margin:0 auto}}
.all-item{{display:flex;gap:16px;align-items:center;background:var(--card);border-radius:8px;padding:14px 16px;text-decoration:none;color:var(--ink)}}
.all-item img{{width:78px;height:auto;flex:none;border-radius:2px 4px 4px 2px}}
.all-item strong{{display:block;font-family:var(--display);font-size:19px;line-height:1.25}}
.all-item em{{display:block;font-size:15px;line-height:1.45;color:var(--ink-soft);margin:5px 0}}
.all-item small{{display:block;font-size:12.5px;letter-spacing:.06em;text-transform:uppercase;color:var(--claret)}}
.all-smaller{{text-align:center;margin:30px auto 0;font-size:16px;color:var(--ink-soft)}}
@media (max-width:820px){{.pp-grid{{grid-template-columns:1fr;gap:22px}}.pp-media{{position:static;padding:18px;max-width:440px;margin:0 auto;width:100%}}.pp-covers{{gap:9px}}.pp-covers.pp-n6{{grid-template-columns:repeat(6,1fr);gap:6px}}.all-hero{{padding:12px 0 44px}}}}
@media (max-width:640px){{.all-buy{{gap:12px}}.all-price{{font-size:32px}}.all-fine{{font-size:13.5px;margin-top:10px}}.pp-points li{{font-size:16px}}}}
.lean-mast{{padding:18px 0 6px}}
.lean-mast .name{{font-size:clamp(32px,5vw,44px);margin:0 0 4px}}
.lean{{font-size:19px}}
.lean .all-hero{{padding:18px 0 48px}}
.lean .all-lead{{font-size:19px;color:var(--ink)}}
.lean .all-cta{{font-size:20px;padding:19px 34px;min-height:60px}}
.lean .all-fine{{font-size:16px}}
.lean .pp-points li{{font-size:18px;padding:6px 0 6px 30px}}
.lean .section{{padding:44px 0}}
.lean .review blockquote,.lean .review p{{font-size:18px}}
.gal{{position:relative}}
.gal-track{{display:flex;overflow-x:auto;scroll-snap-type:x mandatory;scrollbar-width:none;scroll-behavior:smooth;outline-offset:4px}}
.gal-track::-webkit-scrollbar{{display:none}}
.gal-slide{{flex:0 0 100%;scroll-snap-align:center;display:flex;align-items:center;justify-content:center}}
.gal-slide .pp-covers{{width:100%}}
.gal-slide .big{{width:62%;max-width:330px}}
.gal-slide .big img{{width:100%;height:auto;border-radius:3px 6px 6px 3px;box-shadow:0 14px 22px -10px rgba(0,0,0,.6)}}
.gal-btn{{position:absolute;top:calc(50% - 46px);width:46px;height:46px;border-radius:50%;border:0;background:#fbf3e6;color:#2b2622;font-size:26px;line-height:1;cursor:pointer;box-shadow:0 2px 8px rgba(0,0,0,.35)}}
.gal-prev{{left:-12px}}
.gal-next{{right:-12px}}
.gal-cap{{color:#f3ecdd;text-align:center;font-size:16px;margin:12px 0 0;min-height:1.5em}}
.gal-dots{{display:flex;gap:7px;justify-content:center;margin-top:8px;flex-wrap:wrap}}
.gal-dots i{{width:9px;height:9px;border-radius:50%;background:rgba(255,255,255,.35)}}
.gal-dots i.on{{background:#e6c77a}}
.cat-sec{{content-visibility:auto;contain-intrinsic-size:auto 2400px}}
.cat{{max-width:780px;margin:0 auto;display:grid;gap:28px}}
.cat-card{{display:grid;grid-template-columns:200px 1fr;gap:26px;align-items:start;background:var(--card);border-radius:10px;padding:24px}}
.cat-card img{{width:100%;height:auto;border-radius:3px 6px 6px 3px;box-shadow:0 10px 18px -10px rgba(0,0,0,.5)}}
.cat-card h3{{font-family:var(--display);font-size:25px;line-height:1.2;margin:0 0 8px}}
.cat-hook{{font-family:var(--display);font-style:italic;font-size:19px;color:var(--green);margin:0 0 10px}}
.cat-tropes{{font-size:13px;letter-spacing:.06em;text-transform:uppercase;color:var(--claret);margin:0 0 12px}}
.cat-card p.b{{margin:0;font-size:18px}}
@media (max-width:820px){{.lean .pp-covers.pp-n6{{grid-template-columns:repeat(3,1fr);gap:8px;width:66%;margin:0 auto}}.gal-slide .big{{width:44%}}.gal-prev{{left:-6px}}.gal-next{{right:-6px}}}}
@media (max-width:640px){{.cat-card{{grid-template-columns:1fr;text-align:center;padding:22px 18px}}.cat-card img{{max-width:220px;margin:0 auto}}}}
.lean .pp-covers.pp-n12{{grid-template-columns:repeat(4,1fr);gap:10px;width:82%;margin:0 auto}}
.cat-compact{{gap:16px}}
.cat-compact .cat-card{{grid-template-columns:130px 1fr;gap:22px;padding:18px;text-align:left}}
.cat-compact .cat-card img{{margin:0}}
.cat-more summary{{cursor:pointer;font-weight:600;color:var(--claret);font-size:17px;padding:8px 0}}
.cat-more p.b{{padding-top:4px}}
@media (max-width:820px){{.lean .pp-covers.pp-n12{{gap:7px;width:70%;margin:0 auto}}}}
@media (max-width:640px){{.cat-compact .cat-card{{grid-template-columns:92px 1fr;gap:16px;padding:16px}}.cat-compact .cat-card h3{{font-size:21px}}.cat-compact .cat-hook{{font-size:17px}}.cat-compact .cat-tropes{{font-size:12px;margin-bottom:4px}}}}
.pp-blurb{{margin:24px 0 0}}
.pp-blurb .all-lead{{margin:0}}
.pp-blurb p{{margin:0 0 12px}}
.pb-title{{font-family:var(--display);font-size:clamp(22px,2.4vw,28px);line-height:1.2;margin:0 0 6px}}
.pb-hook{{font-family:var(--display);font-style:italic;font-size:20px;color:var(--green)}}
.pb-more{{display:inline-block;margin-top:4px;font-weight:600;color:var(--claret)}}
.lean-steps{{margin:0;padding-left:26px}}
.lean-steps li{{padding:6px 0;font-size:19px}}
@media (max-width:640px){{.lean{{font-size:18px}}.lean .all-lead{{font-size:18px}}.lean .pp-points li{{font-size:17px}}}}
</style>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
{lean_header('../') if lean else site_header('../')}
<main id="main"{' class="lean"' if lean else ''}>
  <section class="all-hero" aria-labelledby="all-title">
    <div class="wrap pp-grid">
      <div class="pp-media">
        {media_html}
      </div>
      <div class="pp-info">
        <span class="kicker">{kicker}</span>
        <h1 id="all-title">{h1}</h1>
        <p class="all-price"><s>${full:.2f}</s>${price:.2f}<b>Save {save}%</b></p>
        {"" if lean else f'<p class="all-lead">{lead}</p>'}
        <a class="btn btn-primary all-cta" href="{bundle}">{cta}</a>
        <p class="all-fine">Emailed to you straight away &#183; Secure checkout &#183; <a href="../{POLICY_SLUG}/">14-day refund</a><br>{TAX_NOTE}</p>
        {f'<div class="pp-blurb" id="pp-blurb" aria-live="polite"><p class="all-lead">{lead}</p></div>' if lean else ""}
        <ul class="pp-points" id="pp-points">
          <li>{n_books.capitalize()} complete ebooks, each with its own happily ever after</li>
          <li>Clean and closed-door, with plenty of slow-burn longing</li>
          <li>EPUB and PDF, DRM free, yours to keep</li>
          <li>Reads on Kindle, Kobo, iPad and phone</li>
        </ul>
        {f'<p class="all-slogan">{slogan}</p>' if slogan and not lean else ""}
{blurb_tpls if lean else ""}
      </div>
    </div>
  </section>
{reviews_html}
{inside_html}
</main>
{GAL_JS if lean else ""}
{sticky_buy(esc(product_name.split(":")[0]), f"{price:.2f}", bundle, "Buy now", f"{full:.2f}")}
{site_footer('../')}
</body>
</html>
"""

def build_all_page():
    return build_set_page(
        ALL_SLUG, ALL_SLUG, ALL_NAME + ": six clean Regency romances",
        "The Titled Gentlemen Collection | Six Clean Regency Romances",
        "Six clean Regency romances by Emma Velott in one set. Three dukes, an earl, a marquess and a rakish viscount, in EPUB and PDF.",
        "For lovers of Regency romance", "Six clean Regency romances. <em>One set.</em>",
        "Three dukes, an earl, a marquess and one rakish viscount, each undone by a lady who will not be managed. Six of Emma Velott's romances, delivered together.",
        ALL_COVER_ORDER,
        ["a-jilted-bride-for-the-battle-scarred-duke", "a-fiery-widow-for-the-cold-duke", "the-rakish-viscounts-pretend-wife"] + [b["slug"] for b in HOLLY],
        ALL_PRICE, ALL_FULL, ALL_SAVE, ALL_BUNDLE, "Buy", "Six books for less than the price of four.",
        "Three Regency romances and three Christmas novellas. Clean, closed-door, and every one ends happily.",
        f'Prefer a smaller set? The <a href="../{BUNDLE_SLUG}/">three Regency romances</a> or the <a href="../{HOLLY_SLUG}/">three Christmas novellas</a> are ${BUNDLE_PRICE:.2f} each.'
        + (f' Want Christmas at Averley too? See <a href="../{WHIT_SLUG}/">{WHIT_NAME}</a>, or get <a href="../{TWELVE_SLUG}/">all twelve books for ${TWELVE_PRICE:.2f}</a>.' if WHIT else ""),
        {b["slug"] for b in CORE + HOLLY}, lean=True)


def build_twelve_page():
    slugs = [b["slug"] for b in WHIT] + [b["slug"] for b in CORE] + [b["slug"] for b in HOLLY]
    return build_set_page(
        TWELVE_SLUG, TWELVE_SLUG, TWELVE_NAME + ": twelve clean Regency romances",
        "The Emma Velott Twelve-Book Collection | Twelve Clean Regency Romances",
        "Twelve clean Regency romances by Emma Velott in one set: The Whitlock Brothers, three Regency romances and three Hollybourne Christmas novellas. EPUB and PDF.",
        "Best value &#183; all twelve books", "Twelve clean Regency romances. <em>One set.</em>",
        "Dukes, rakes, officers and the ladies who will not be managed. All twelve books, delivered together, for less than the price of six.",
        slugs, slugs,
        TWELVE_PRICE, TWELVE_FULL, TWELVE_SAVE, TWELVE_BUNDLE, "Buy", "Twelve books for less than the price of six.",
        "The six Whitlock Brothers Christmas romances, three Regency romances and three Hollybourne Christmas novellas. Clean, closed-door, and every one ends happily.",
        f'Prefer a smaller set? <a href="../{WHIT_SLUG}/">{WHIT_NAME}</a> and <a href="../{ALL_SLUG}/">{ALL_NAME}</a> are ${ALL_PRICE:.2f} each.',
        {b["slug"] for b in TWELVE}, lean=True, offer_only=True)


def build_whit_page():
    slugs = [b["slug"] for b in WHIT]
    return build_set_page(
        WHIT_SLUG, WHIT_SLUG, WHIT_NAME + ": all six clean Regency Christmas romances",
        "The Whitlock Brothers Collection | Six Clean Regency Christmas Romances",
        "All six Whitlock Brothers Christmas romances by Emma Velott in one set: a duke, a rake, a captain and the three officers he brought home. EPUB and PDF.",
        "New this winter &#183; The Whitlock Brothers", "Six Christmas love stories. <em>One family.</em>",
        "A duke who has banned Christmas, a rake with a pretend betrothal, a captain home at last, and the major, the lieutenant and the surgeon who served beside him. One meddling Dowager Duchess has a list.",
        [slugs[i] for i in (3, 1, 0, 2, 4, 5)] if len(slugs) == 6 else slugs,
        slugs,
        WHIT_PRICE, WHIT_FULL, WHIT_SAVE, WHIT_BUNDLE, "Buy", "Six books for less than the price of four.",
        "Six linked Christmas novellas, each with its own couple. Clean, closed-door, and every one ends happily.",
        f'Looking for scarred dukes and a snowbound inn? <a href="../{ALL_SLUG}/">{ALL_NAME}</a> is ${ALL_PRICE:.2f}.',
        set(slugs), lean=True)


def build_binge_page():
    """Landing page for the "Christmas video 1" Meta ad. It repeats the video: same headline, same
    covers in the same order, one offer. Kept out of Google, because the Whitlock set page is the one to rank."""
    url = f"{SITE}/{BINGE_SLUG}/"
    title = "Your Winter Binge Read | The Whitlock Brothers by Emma Velott"
    desc = "Six clean Regency winter romances in one set. EPUB and PDF, delivered by email."
    lines = {
        "the-duke-hates-christmas": "A duke who hates Christmas",
        "the-rake-loves-christmas": "A wicked rake",
        "the-captain-comes-home-for-christmas": "A captain coming home",
        "the-major-stops-a-christmas-elopement": "A major in pursuit",
        "the-lieutenant-courts-his-wife-for-christmas": "A lieutenant courting his own wife",
        "the-surgeon-proposes-by-christmas": "A surgeon with a deadline",
    }
    covers = "\n".join(f'        <img src="../covers/{b["slug"]}.jpg" width="500" height="800" alt="{cover_alt(b)}" {PRIORITY.strip() if i < 3 else ""}>' for i, b in enumerate(WHIT))
    rows = "\n".join(f"""        <li>
          <a href="../{b['slug']}/"><img src="../covers/{b['slug']}.jpg" width="500" height="800" loading="lazy" decoding="async" alt="{cover_alt(b)}"></a>
          <div><h3>{lines[b['slug']]}</h3><p>{esc(b['hook'].strip(chr(8220) + chr(8221)))}</p><cite>{esc(b['title'])}</cite></div>
        </li>""" for b in WHIT)
    # These are reviews of Emma's earlier books, and the heading and captions say so.
    picks = [("@readwithamy84", "the-rakish-viscounts-pretend-wife"), ("@be_bookish_book_", "a-jilted-bride-for-the-battle-scarred-duke"),
             ("@the.data.reader", "a-fiery-widow-for-the-cold-duke")]
    names = {b["slug"]: b["title"] for b in BOOKS}
    chosen = [r for who, slug in picks for r in REVIEWS if r["name"] == who and r["book"] == slug]
    quotes = "\n".join(f"""        <figure class="review"><blockquote>&#8220;{esc(r['quote'])}&#8221;</blockquote><figcaption>{esc(r['name'])}, about <em>{esc(names[r['book']])}</em></figcaption></figure>""" for r in chosen)
    first = WHIT[0]["slug"]
    sample = f'<p class="xb-sample">Want a taste first? <a href="../{first}/sample/">Read the opening of Book One free</a></p>' if first in SAMPLES else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="robots" content="noindex,follow">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Emma Velott">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}/thumbs/{WHIT_SLUG}.jpg">
{head_assets('../')}
<style>
.xb{{font-size:19px}}
.xb-hero{{background:#5a1a1f;color:#fbf3e6;padding:48px 0 56px}}
.xb-grid{{display:grid;grid-template-columns:1fr 1.05fr;gap:12px 60px;align-items:center;grid-template-areas:"head covers" "buy covers";grid-template-rows:auto 1fr}}
.xb-head{{grid-area:head;align-self:end}}
.xb-covers{{grid-area:covers;display:grid;grid-template-columns:repeat(3,1fr);gap:14px}}
.xb-buy{{grid-area:buy;align-self:start}}
.xb-covers img{{width:100%;border-radius:2px 5px 5px 2px;box-shadow:0 12px 20px -10px rgba(0,0,0,.65)}}
.xb h1{{color:#fff;font-size:clamp(34px,5vw,58px);margin:0 0 14px}}
.xb-head p{{margin:0;font-size:21px;line-height:1.5}}
.xb-price{{font-family:var(--display);font-size:42px;line-height:1;margin:14px 0 18px}}
.xb-price s{{font:400 20px var(--body);color:#e3c9bd;margin-right:10px}}
.xb-price span{{font:600 17px var(--body);color:var(--gold-soft);margin-left:10px;white-space:nowrap}}
.xb .btn-gold{{display:flex;background:var(--gold-soft);color:#2b2622;font-size:21px;font-weight:700;min-height:62px;max-width:440px}}
.xb .btn-gold:hover{{background:#e6cd98}}
.xb-fine{{font-size:16px;margin:14px 0 0}}
.xb .section{{padding:56px 0}}
.xb .section-head{{margin-bottom:32px}}
.xb-list{{list-style:none;margin:0 auto;padding:0;max-width:980px;display:grid;grid-template-columns:1fr 1fr;gap:30px 44px}}
.xb-list li{{display:grid;grid-template-columns:104px 1fr;gap:20px;align-items:start}}
.xb-list img{{width:100%;border-radius:2px 4px 4px 2px}}
.xb-list h3{{font-size:23px;margin:0 0 6px}}
.xb-list p{{margin:0 0 6px;font-size:18px;line-height:1.5}}
.xb-list cite{{font-size:16px;color:var(--claret)}}
.xb-sample{{margin:16px 0 0;font-size:16px}}
.xb-sample a{{color:var(--claret);font-weight:600}}
.xb-how{{margin:0 auto;max-width:560px;padding-left:26px}}
.xb-how li{{padding:6px 0}}
.xb-end{{text-align:center;margin-top:36px}}
.xb-end .btn-gold{{margin:0 auto;background:var(--claret);color:#fff}}
.xb-end .btn-gold:hover{{background:var(--claret-2)}}
.lean-mast{{padding:16px 0 10px}}
.lean-mast .name{{font-size:clamp(32px,5vw,44px);margin:0 0 4px}}
.xb-foot{{text-align:center;font-size:16px;color:#f3ecdd;padding:26px 20px 34px}}
.xb-foot a{{color:#f3ecdd}}
.has-sticky .xb-foot{{padding-bottom:110px}}
@media (max-width:820px){{
.xb-hero{{padding:22px 0 34px}}
.xb-grid{{grid-template-columns:1fr;grid-template-areas:"head" "covers" "buy";grid-template-rows:auto;gap:16px;text-align:center;justify-items:center}}
.xb h1{{margin-bottom:8px}}
.xb-head p{{font-size:18px}}
.xb-covers{{gap:8px;width:76%;max-width:400px}}
.xb-buy{{width:100%;max-width:440px}}
.xb-price{{margin:4px 0 14px;font-size:36px}}
.xb-list{{grid-template-columns:1fr;max-width:560px}}
}}
@media (max-width:640px){{.xb,.xb-list p{{font-size:18px}}.xb-list li{{grid-template-columns:88px 1fr;gap:16px}}.xb .section{{padding:42px 0}}}}
</style>
</head>
<body data-quick>
<a class="skip" href="#main">Skip to content</a>
{lean_header('../')}
<main id="main" class="xb">
  <section class="xb-hero" aria-labelledby="xb-title">
    <div class="wrap xb-grid">
      <div class="xb-head">
        <h1 id="xb-title">Your winter binge read</h1>
        <p>Six clean Regency romances. One set.</p>
      </div>
      <a class="xb-covers" href="{WHIT_BUNDLE}" aria-label="Get all six books">
{covers}
      </a>
      <div class="xb-buy">
        <p class="xb-price"><s>${WHIT_FULL:.2f}</s>${WHIT_PRICE:.2f}<span>Save {WHIT_SAVE}%</span></p>
        <a class="btn btn-gold" href="{WHIT_BUNDLE}">Get all six books</a>
        <p class="xb-fine">Ebooks, emailed to you straight away.<br>Read on Kindle, Kobo, iPad or phone.<br>Secure checkout. Full refund within 14 days.</p>
      </div>
    </div>
  </section>
  <section class="section" aria-labelledby="xb-books">
    <div class="wrap">
      <div class="section-head"><h2 id="xb-books">Who will you fall for first?</h2></div>
      <ul class="xb-list">
{rows}
      </ul>
      <div class="xb-end">
        <a class="btn btn-gold" href="{WHIT_BUNDLE}">Get all six for ${WHIT_PRICE:.2f}</a>
        {sample}
      </div>
    </div>
  </section>
  <section class="section tinted" aria-labelledby="xb-reviews">
    <div class="wrap">
      <div class="section-head"><h2 id="xb-reviews">Readers on Emma&#8217;s earlier romances</h2></div>
      <div class="reviews">
{quotes}
      </div>
    </div>
  </section>
  <section class="section" aria-labelledby="xb-how">
    <div class="wrap">
      <div class="section-head"><h2 id="xb-how">How it works</h2></div>
      <ol class="xb-how">
        <li>Press the button and pay by card or PayPal.</li>
        <li>All six books arrive by email straight away, as EPUB and PDF.</li>
        <li>Make some tea and start with the duke.</li>
      </ol>
      <div class="xb-end">
        <a class="btn btn-gold" href="{WHIT_BUNDLE}">Get all six books</a>
        <p class="xb-fine">${WHIT_PRICE:.2f} for the set. <a href="../{POLICY_SLUG}/">14-day refund</a>. {TAX_NOTE}</p>
      </div>
    </div>
  </section>
</main>
{sticky_buy("All six books", f"{WHIT_PRICE:.2f}", WHIT_BUNDLE, "Buy now", f"{WHIT_FULL:.2f}")}
<footer class="xb-foot">Questions? Email <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a> &#183; <a href="../{PRIVACY_SLUG}/">Privacy</a></footer>
</body>
</html>
"""


def build_collection_page():
    core = [b["slug"] for b in CORE]
    return build_set_page(
        BUNDLE_SLUG, "the-emma-velott-collection", "The Emma Velott Regency Collection: three clean Regency romances",
        "The Emma Velott Regency Collection | Three Clean Regency Romances",
        "Two brooding dukes and one rakish viscount: three of Emma Velott's clean Regency romances in one bundle, in EPUB and PDF.",
        "The Emma Velott Regency Collection", "Two brooding dukes, one rakish viscount. <em>One bundle.</em>",
        "A scarred recluse, a cold duke with a fiery new housekeeper, and a rake snowed in with a governess who wants none of him. Every happily-ever-after, delivered together.",
        BUNDLE_COVER_ORDER,
        ["a-jilted-bride-for-the-battle-scarred-duke", "a-fiery-widow-for-the-cold-duke", "the-rakish-viscounts-pretend-wife"],
        BUNDLE_PRICE, BUNDLE_FULL, BUNDLE_SAVE, BUNDLE, "Get all three books", "",
        "Two full-length duke romances and one novella. Clean, closed-door, and every one ends happily.",
        (f'Want the Christmas novellas too? <a href="../{ALL_SLUG}/">Get all six books</a> for ${ALL_PRICE:.2f}.' if ALL_BUNDLE and HOLLY else ""),
        set(core))


# ---------- reading guides ----------

def guide_links_for(b):
    """Small 'If you like...' block on a book page, linking the guides that feature it."""
    gs = [g for g in GUIDES if any(x["slug"] == b["slug"] for x in g["books"])]
    if not gs:
        return ""
    links = "".join(f'<li><a href="../{g["slug"]}/">{esc(g["h1"])}</a></li>' for g in gs)
    return f"""  <section class="section" style="padding-top:8px;padding-bottom:8px">
    <div class="wrap narrow">
      <h2 style="font-size:26px;margin-bottom:8px">Find more books like this</h2>
      <ul class="glist">{links}</ul>
    </div>
  </section>"""


GUIDE_CSS = """<style>
.gbody h2{font-size:30px;margin:44px 0 12px}
.gbody p{font-size:18px}
.glead{font-size:21px!important;color:var(--ink-soft);font-style:italic;font-family:var(--display)}
.glist{list-style:none;padding:0;margin:0;display:flex;flex-wrap:wrap;gap:10px 22px}
.glist a{color:var(--claret)}
.ghero{display:flex;gap:28px;align-items:center}
.ghero svg{flex:0 0 130px;width:130px;height:130px}
@media (max-width:640px){.ghero{flex-direction:column;align-items:flex-start}.ghero svg{width:96px;height:96px;flex-basis:96px}}
.gossip{margin:40px 0 8px;background:#fbf6ea;border:1px solid #d8bd85;padding:26px 30px 22px;position:relative;box-shadow:4px 4px 0 #efe3c8}
.gossip .mast{font-family:var(--display);font-size:26px;font-weight:600;text-align:center;letter-spacing:.04em;border-bottom:3px double var(--ink);padding-bottom:6px;margin-bottom:4px}
.gossip .date{text-align:center;font-size:12px;letter-spacing:.14em;text-transform:uppercase;color:var(--ink-soft);margin-bottom:14px}
.gossip p{font-family:var(--display);font-size:18px;line-height:1.65;margin:0}
.gossip p::first-letter{font-size:46px;float:left;line-height:.9;padding:4px 8px 0 0;color:var(--claret)}
.gossip .sig{display:block;text-align:right;font-style:italic;margin-top:10px;color:var(--ink-soft);font-family:var(--display)}
.pq{margin:34px 0 36px;padding:0 0 0 clamp(18px,7%,54px);max-width:640px}
.pq blockquote{margin:0;font-family:var(--display);font-weight:500;font-size:clamp(22px,3vw,27px);line-height:1.4;color:var(--claret);text-indent:-.42em}
.pq figcaption{margin-top:10px;font-size:16px;line-height:1.5;color:var(--ink-soft)}
.pq figcaption a{color:var(--ink);text-underline-offset:3px}
.ticks{background:var(--card);border-radius:10px;padding:24px 28px;margin:40px 0}
.ticks h2{margin-top:0!important;font-size:26px!important}
.ticks label{display:flex;gap:12px;align-items:flex-start;padding:7px 0;cursor:pointer;font-size:17px}
.ticks input{accent-color:var(--claret);width:20px;height:20px;margin-top:4px;flex:0 0 20px}
.ticks .verdict{margin:12px 0 0;font-family:var(--display);font-style:italic;color:var(--claret);min-height:1.6em}
.gpin{margin:48px auto;text-align:center}
.gpin img{width:100%;max-width:340px;height:auto;border-radius:8px;box-shadow:0 10px 30px rgba(60,30,30,.18)}
.gpin figcaption{margin-top:14px;font-size:15px;color:var(--ink-soft)}
.gpin .btn{margin-top:10px;background:#bd2c35;color:#fff}
.ghub{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:44px 56px}
.ghub article{padding:0}
.ghub article svg{width:64px;height:64px;margin-bottom:8px}
.ghub h2{font-size:26px;margin:0 0 8px}
.ghub h2 a{text-decoration:none;color:inherit}
@media (max-width:760px){.ghub{grid-template-columns:1fr}}
.glead2{font-size:18px!important;color:var(--ink-soft)}
.gjump{display:flex;flex-wrap:wrap;gap:2px 20px;align-items:baseline;margin:24px 0 4px;font-size:16px}
.gjump span{font-family:var(--display);font-style:italic;color:var(--ink-soft)}
.gjump a{color:var(--claret);text-underline-offset:4px;padding:4px 0}
.gjump a:hover{color:var(--ink)}
.ogroup{margin:40px 0 8px;overflow:hidden}
.ogroup h3{font-size:25px;margin:0 0 6px;padding-bottom:8px;border-bottom:1px solid #e6d6b0}
.oimg{float:right;width:210px;margin:18px 0 18px 30px}
.oimg img{width:100%;height:auto;mix-blend-mode:multiply}
.gbanner{margin:30px 0 0}
.gbanner img{width:100%;height:auto;mix-blend-mode:multiply}
.gbanner.photo img{mix-blend-mode:normal}
.gbanner figcaption{font-size:15px;line-height:1.45;margin-top:10px;color:var(--ink-soft);font-style:italic}
.oimg figcaption{font-size:14px;line-height:1.45;margin-top:8px;color:var(--ink-soft);font-style:italic}
.oimg figcaption a{color:var(--claret)}
.obooks{padding-left:2.1em;margin:14px 0 0}
.obooks li{margin:0 0 22px;padding-left:4px}
.obooks li::marker{font-family:var(--display);font-weight:600;color:var(--claret);font-size:20px}
.obooks h4{font-family:var(--display);font-size:21px;margin:0 0 4px;line-height:1.3}
.oreads{list-style:none;padding:0;margin:26px 0 0}
.oreads li{padding:0}
.obooks h3{font-family:var(--display);font-size:21px;margin:0 0 4px;line-height:1.3}
.obooks h3 a{color:var(--ink);text-decoration:none;border-bottom:1px solid #d8bd85}
.obooks h3 a:hover{color:var(--claret)}
.obooks h4 a{color:var(--ink);text-decoration:none;border-bottom:1px solid #d8bd85}
.obooks h4 a:hover{color:var(--claret)}
.obooks .by{font-size:16px;font-weight:400;font-style:italic;color:var(--ink-soft)}
.obooks p{margin:0 0 6px}
.obooks .heat{font-size:14px!important;letter-spacing:.04em;color:var(--claret);margin:0}
@media (max-width:640px){.oimg{float:none;width:62%;margin:16px auto 6px}}
.gsec{overflow:hidden}
.gsteps{padding-left:1.5em;margin:6px 0 18px;font-size:18px}
.gsteps li{margin:0 0 10px;padding-left:4px}
.oimg.appicon{width:112px}
.oimg.appicon img{mix-blend-mode:normal}
@media (max-width:640px){.oimg.appicon{float:right;width:84px;margin:6px 0 10px 18px}}
.rcards{clear:both;margin:30px 0 20px;display:grid;gap:34px}
.rcard{display:grid;grid-template-columns:128px 1fr;gap:26px;align-items:center}
.rcard img{width:100%;height:auto;display:block;box-shadow:0 16px 26px -16px rgba(43,38,34,.6)}
.rcard .rk{display:block;font-family:var(--display);font-style:italic;font-size:17px;color:var(--claret)}
.rcard .rt{font-family:var(--display);font-size:24px;line-height:1.2;font-weight:600;margin:2px 0 8px}
.rcard .rt a{color:var(--ink);text-decoration:none}
.rcard .rt a:hover{color:var(--claret)}
.rcard p{font-size:17px;line-height:1.55;margin:0 0 8px}
.rcard .rl{display:flex;flex-wrap:wrap;gap:2px 22px;font-size:16px}
.rcard .rl a{color:var(--green);text-underline-offset:4px;padding:4px 0}
@media (max-width:640px){.rcard{grid-template-columns:96px 1fr;gap:18px;align-items:start}.rcard .rt{font-size:21px}}
.gsec .oimg{margin-top:6px}
.gtable{overflow-x:auto;margin:22px 0 10px}
.gtable table{width:100%;border-collapse:collapse;font-size:17px;border-top:2px solid var(--ink);border-bottom:2px solid var(--ink)}
.gtable caption{text-align:left;font-size:14px;color:var(--ink-soft);padding:0 0 8px;font-style:italic}
.gtable th,.gtable td{padding:10px 14px 10px 0;text-align:left;vertical-align:baseline}
.gtable tbody tr:first-child>*{padding-top:14px}
.gtable thead th{font-family:var(--display);font-size:16px;font-style:italic;font-weight:500;color:var(--ink-soft);border-bottom:1px solid var(--ink)}
.gtable tbody th{font-family:var(--display);font-size:17px;white-space:nowrap}
@media (max-width:640px){.gtable table{font-size:15px}.gtable th,.gtable td{padding:9px 10px 9px 0}.gtable tbody th{white-space:normal;font-size:15px}.gtable thead th{font-size:15px}}
.quiz{background:var(--card);border-radius:10px;padding:30px 32px;margin:48px 0}
.quiz fieldset{border:0;padding:0;margin:0 0 22px}
.quiz legend{font-family:var(--display);font-size:21px;font-weight:600;margin-bottom:8px}
.quiz label{display:block;padding:5px 0;cursor:pointer}
.quiz input{accent-color:var(--claret);margin-right:10px}
.quiz .result{margin-top:18px;padding:22px 24px;border:1px solid #d8bd85;border-radius:8px;background:#fbf6ea;display:none}
.quiz .result.show{display:block}
.quiz .result h3{font-size:26px;margin-bottom:6px}
</style>"""

_G = 'fill="none" stroke="#7a2e33" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"'
_A = 'fill="none" stroke="#b08c48" stroke-width="1.6" stroke-linecap="round"'
ICONS = {
    # original line drawings, claret with antique gold accents
    "fan": f"""<svg viewBox="0 0 120 120" aria-hidden="true"><g {_G}><path d="M60 98 L14 52 A65 65 0 0 1 106 52 Z"/><path d="M60 98 L26 40"/><path d="M60 98 L42 32"/><path d="M60 98 L60 29"/><path d="M60 98 L78 32"/><path d="M60 98 L94 40"/></g><g {_A}><path d="M22 46 A58 58 0 0 1 98 46"/><circle cx="60" cy="98" r="5"/><path d="M60 103 q-6 10 2 14"/></g></svg>""",
    "ring": f"""<svg viewBox="0 0 120 120" aria-hidden="true"><g {_G}><circle cx="60" cy="72" r="30"/><circle cx="60" cy="72" r="23"/></g><g {_A}><path d="M48 40 L60 24 L72 40 L60 50 Z"/><path d="M48 40 H72"/><path d="M30 26 l4 4 M90 26 l-4 4 M60 10 v6"/></g></svg>""",
    "rose": f"""<svg viewBox="0 0 120 120" aria-hidden="true"><g {_G}><path d="M60 30 c-14 0-22 10-22 20 0 12 10 20 22 20 s22-8 22-20c0-10-8-20-22-20z"/><path d="M60 38 c-7 0-11 6-11 12 0 7 5 11 11 11"/><path d="M60 46 c4 0 6 3 6 6"/><path d="M60 70 v40"/></g><g {_A}><path d="M60 92 c-10-6-20-4-24 2 8 4 18 4 24-2z"/><path d="M60 84 c10-6 20-4 24 2-8 4-18 4-24-2z"/><path d="M58 100 l-4-3 M62 104 l4-3"/></g></svg>""",
    "teacup": f"""<svg viewBox="0 0 120 120" aria-hidden="true"><g {_G}><path d="M24 50 h60 v8 c0 18-12 30-30 30 s-30-12-30-30z"/><path d="M84 56 c12 0 14 18 0 18"/><path d="M14 96 h80"/></g><g {_A}><path d="M44 40 c-4-6 4-10 0-18"/><path d="M58 40 c-4-6 4-10 0-18"/><path d="M38 66 c6 4 26 4 32 0"/></g></svg>""",
    "quill": f"""<svg viewBox="0 0 120 120" aria-hidden="true"><g {_G}><path d="M30 104 C40 70 62 34 100 14 C92 46 70 78 38 96"/><path d="M30 104 l8-8"/><path d="M14 108 h40"/></g><g {_A}><path d="M48 80 L86 28"/><path d="M58 64 l-10-2 M66 52 l-10-2 M74 40 l-9-2"/><circle cx="88" cy="104" r="8"/><path d="M80 104 h16"/></g></svg>""",
}


def _quote_html(q, prefix="../"):
    by_slug = {b["slug"]: b for b in BOOKS}
    b = by_slug[q["book"]]
    return f"""      <figure class="pq">
        <blockquote>&#8220;{esc(q['text'])}&#8221;</blockquote>
        <figcaption>{esc(q['who'])}. From <a href="{prefix}{b['slug']}/"><em>{esc(b['title'])}</em></a></figcaption>
      </figure>"""


TICK_JS = """<script>
document.querySelectorAll('.ticks').forEach(function(box){
  var out=box.querySelector('.verdict'),cs=box.querySelectorAll('input'),
  msgs=['Tick away, dear reader. No one is watching. Probably.','A mild inclination. Perfectly respectable.','Two? Your aunt is beginning to wonder about you.','Three. You are, as the matrons say, quite far gone.','Four. There is no hope for you, and we could not be more pleased.','All five. Fetch the smelling salts and the books below.'];
  function upd(){var n=0;cs.forEach(function(c){if(c.checked)n++});out.textContent=msgs[n];}
  cs.forEach(function(c){c.addEventListener('change',upd)});upd();
});
</script>"""


def _guide_para(p):
    """Escape a guide paragraph, then turn [text](address) into a link."""
    def link(m):
        ext = ' target="_blank" rel="noopener"' if m.group(2).startswith("http") else ""
        return f'<a href="{m.group(2)}"{ext}>{m.group(1)}</a>'
    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, esc(p))


def build_guide(g):
    url = f"{SITE}/{g['slug']}/"
    by_slug = {b["slug"]: b for b in BOOKS}
    picks = [(by_slug[x["slug"]], x["why"]) for x in g["books"]]
    if g.get("books_from_kobo"):  # list every book that has a "kobo" link in books.json
        whys = {x["slug"]: x["why"] for x in g["books"]}
        order = [b for b, _ in picks] + [b for b in BOOKS if b["slug"] not in whys]
        picks = [(b, whys.get(b["slug"], b["short"])) for b in order if b.get("kobo")]

    def card(b, why):
        return f"""      <article class="book">
        <div class="frame"><a href="../{b['slug']}/"><img src="../covers/{b['slug']}.jpg" width="500" height="800" loading="lazy" alt="{cover_alt(b)}"></a></div>
        <div>
          <span class="kicker">{esc(b['kicker'])}</span>
          <h3><a href="../{b['slug']}/">{esc(b['title'])}</a></h3>
          <p class="subtitle">{esc(b['subtitle'])}</p>
          <p class="tropes">{tropes_html(b['tropes'])}</p>
          <p class="blurb">{esc(why)}</p>
          {buy_row(b, chr(10) + '            <a class="more-link" href="../' + b['slug'] + '/">Read more about this book</a>')}
          {sample_link(b, '../' + b['slug'] + '/')}
        </div>
      </article>"""

    share_img = f"{SITE}/" + (g.get("og_image") or f"covers/{picks[0][0]['slug']}.jpg")
    sections = []
    quotes = list(g.get("quotes", []))
    read_items = []
    for i, sec in enumerate(g["sections"]):
        paras = "\n".join(f"      <p>{_guide_para(p)}</p>" for p in sec["paras"])
        sid = f' id="{sec["id"]}"' if sec.get("id") else ""
        if sec.get("steps"):
            paras += "\n      <ol class=\"gsteps\">" + "".join(f"<li>{_guide_para(p)}</li>" for p in sec["steps"]) + "</ol>"
        paras += "".join(f"\n      <p>{_guide_para(p)}</p>" for p in sec.get("after", []))
        if sec.get("img") and os.path.exists(sec["img"]["src"]):
            im = sec["img"]
            pic = (f'      <figure class="oimg{" " + im["cls"] if im.get("cls") else ""}"><img src="../{im["src"]}" width="{im["w"]}" height="{im["h"]}" loading="lazy" alt="{esc(im["alt"])}">'
                   + (f'<figcaption>{esc(im["caption"])}</figcaption>' if im.get("caption") else "") + '</figure>')
            sections.append(f"""      <div class="gsec"><h2{sid}>{esc(sec['h2'])}</h2>\n{pic}\n{paras}</div>""")
        else:
            sections.append(f"      <h2{sid}>{esc(sec['h2'])}</h2>\n{paras}")
        if sec.get("table"):
            t = sec["table"]
            head = "".join(f"<th scope=\"col\">{esc(c)}</th>" for c in t["head"])
            rows = "".join("<tr>" + "".join(
                (f"<th scope=\"row\">{esc(c)}</th>" if j == 0 else f"<td>{esc(c)}</td>") for j, c in enumerate(r)) + "</tr>"
                for r in t["rows"])
            sections.append(f"""      <div class="gtable"><table><caption>{esc(t['caption'])}</caption><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>""")
        if sec.get("quote"):
            sections.append(_quote_html(sec["quote"]))
        if sec.get("cards"):  # her own books, placed right under the section they belong to
            rc = "\n".join(f"""        <article class="rcard">
          <a href="../{x['slug']}/"><img src="../covers/{x['slug']}.jpg" width="500" height="800" loading="lazy" alt="{cover_alt(by_slug[x['slug']])}"></a>
          <div><span class="rk">{esc(x['label'])}</span>
            <h3 class="rt"><a href="../{x['slug']}/">{esc(by_slug[x['slug']]['title'])}</a></h3>
            <p>{esc(x['why'])}</p>
            <div class="rl"><a href="../{x['slug']}/">See the book</a>{f'<a href="../{x["slug"]}/sample/">Read chapter one free</a>' if x['slug'] in SAMPLES else ''}</div></div>
        </article>""" for x in sec["cards"])
            sections.append(f"""      <div class="rcards">
{rc}
      </div>""")
        if sec.get("reads"):  # books by other authors, listed right under the section they belong to
            from urllib.parse import quote_plus
            rows = []
            for ob in sec["reads"]:
                gr = "https://www.goodreads.com/search?q=" + quote_plus(ob["title"] + " " + ob["author"])
                read_items.append({"@type": "ListItem", "position": len(read_items) + 1, "item": {
                    "@type": "Book", "name": ob["title"], "author": {"@type": "Person", "name": ob["author"]}}})
                rows.append(f"""        <li><h3><a href="{gr}" target="_blank" rel="noopener">{esc(ob['title'])}</a> <span class="by">by {esc(ob['author'])}</span></h3>
          <p>{esc(ob['take'])}</p>
          <p class="heat">Heat level: {esc(ob['heat'])}</p></li>""")
            sections.append('      <ul class="obooks oreads">\n' + chr(10).join(rows) + "\n      </ul>")
        if i in (0, 2) and quotes:
            sections.append(_quote_html(quotes.pop(0)))
        if i == 1 and g.get("checklist"):
            items = "\n".join(f'        <label><input type="checkbox"> <span>{esc(c)}</span></label>' for c in g["checklist"])
            sections.append(f"""      <div class="ticks">
        <h2>{esc(g['checklist_heading'])}</h2>
        <p class="small" style="margin:0 0 8px;color:var(--ink-soft)">Tick all that apply. We shan't tell.</p>
{items}
        <p class="verdict" aria-live="polite"></p>
      </div>""")
    for q in quotes:
        sections.append(_quote_html(q))
    if g.get("pin"):
        from urllib.parse import quote as _q
        img = f"{SITE}/pins/{g['pin']}.jpg"
        save = ("https://www.pinterest.com/pin/create/button/?url=" + _q(url, safe="") +
                "&media=" + _q(img, safe="") + "&description=" + _q(g["h1"] + " | Emma Velott", safe=""))
        sections.append(f"""      <figure class="gpin">
        <img src="../pins/{g['pin']}.jpg" width="1000" height="1500" loading="lazy" alt="{esc(g['h1'])}, a reading guide by Emma Velott">
        <figcaption>Pin it for later, so you can find it again when the ton is being tiresome.</figcaption>
        <a class="btn" href="{save}" target="_blank" rel="noopener">Save to Pinterest</a>
      </figure>""")
    gossip = ""
    if g.get("gossip"):
        gossip = f"""      <aside class="gossip" aria-label="From the society pages">
        <div class="mast">The Mayfair Murmur</div>
        <div class="date">Society intelligence of a most pressing nature</div>
        <p>{esc(g['gossip'])}</p>
        <span class="sig">Yours in confidence, A Lady Who Notices</span>
      </aside>"""
    faq = "\n".join(f"""        <details><summary>{esc(f['q'])}</summary><p>{esc(f['a'])}</p></details>""" for f in g["faq"])
    others = [o for o in GUIDES if o["slug"] != g["slug"]]
    other_links = "".join(f'<li><a href="../{o["slug"]}/">{esc(o["h1"])}</a></li>' for o in others)
    other_links += f'<li><a href="../{DUKE_SLUG}/">Clean Duke Romance Books</a></li><li><a href="../{XMAS_SLUG}/">Clean Christmas Regency Romance</a></li>'

    # Books by other authors, grouped by mood, each group with an optional picture
    from urllib.parse import quote_plus as _qp
    more = g.get("others")
    more_html, more_items = "", []
    if more:
        groups, n = [], 0
        for grp in more["groups"]:
            fig = ""
            if grp.get("img"):
                cap = esc(grp.get("img_caption", ""))
                if grp.get("img_link"):
                    cap = f'<a href="{grp["img_link"]}">{cap}</a>'
                pic = f'''<img src="../{grp['img']}" width="1000" height="1500" loading="lazy" alt="{esc(grp['img_alt'])}">'''
                if grp.get("img_link"):
                    pic = f'<a href="{grp["img_link"]}">{pic}</a>'
                fig = f"""        <figure class="oimg">{pic}<figcaption>{cap}</figcaption></figure>"""
            items = []
            start = n + 1
            for ob in grp["books"]:
                n += 1
                gr = "https://www.goodreads.com/search?q=" + _qp(ob["title"] + " " + ob["author"])
                more_items.append({"@type": "ListItem", "position": n, "item": {
                    "@type": "Book", "name": ob["title"], "author": {"@type": "Person", "name": ob["author"]}}})
                items.append(f"""          <li><h4><a href="{gr}" target="_blank" rel="noopener">{esc(ob['title'])}</a> <span class="by">by {esc(ob['author'])}</span></h4>
            <p>{esc(ob['take'])}</p>
            <p class="heat">Heat level: {esc(ob['heat'])}</p></li>""")
            groups.append(f"""      <div class="ogroup">
        <h3>{esc(grp['h3'])}</h3>
{fig}
        <ol class="obooks" start="{start}">
{chr(10).join(items)}
        </ol>
      </div>""")
        more_html = f"""  <section class="section" aria-labelledby="others-title">
    <div class="wrap narrow gbody">
      <h2 id="others-title">{esc(more['heading'])}</h2>
      <p>{esc(more['intro'])}</p>
{chr(10).join(groups)}
    </div>
  </section>"""
    lead_more = "\n".join(f'      <p class="glead2">{esc(p)}</p>' for p in g.get("lead_more", []))
    if g.get("banner"):
        bn = g["banner"]
        lead_more += (f'\n      <figure class="gbanner{" photo" if bn.get("photo") else ""}"><img src="../{bn["src"]}" width="{bn["w"]}" height="{bn["h"]}" alt="{esc(bn["alt"])}">'
                      f'<figcaption>{esc(bn["caption"])}</figcaption></figure>')
    jump = ""
    if g.get("jump"):
        jump = '      <nav class="gjump" aria-label="On this page"><span>On this page</span>' + "".join(
            f'<a href="#{j[0]}">{esc(j[1])}</a>' for j in g["jump"]) + "</nav>"

    ld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "Article", "headline": g["h1"], "description": g["desc"], "url": url,
             "author": {"@type": "Person", "name": "Emma Velott", "url": SITE + "/"},
             "publisher": {"@type": "Person", "name": "Emma Velott"},
             "dateModified": TODAY, "image": f"{share_img}",
             "mentions": [{"@type": "Book", "name": b["title"], "url": f"{SITE}/{b['slug']}/",
                           "author": {"@type": "Person", "name": "Emma Velott"}} for b, _ in picks]},
            {"@type": "FAQPage", "mainEntity": [
                {"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}}
                for f in g["faq"]]},
            {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
                {"@type": "ListItem", "position": 2, "name": "Reading Guides", "item": f"{SITE}/{GUIDES_SLUG}/"},
                {"@type": "ListItem", "position": 3, "name": g["h1"], "item": url}]},
        ] + ([{"@type": "ItemList", "name": g["others"]["heading"], "itemListElement": more_items}] if more_items else [])
          + ([{"@type": "ItemList", "name": g["h1"], "itemListElement": read_items}] if read_items else []),
    }
    cards_html = chr(10).join(card(b, why) for b, why in picks)
    if g["slug"] == KOBO_GUIDE_SLUG:  # no link from the Kobo guide to itself
        cards_html = cards_html.replace(KOBO_WHAT, "")
    picks_html = f"""  <section class="section tinted" aria-labelledby="picks-title">
    <div class="wrap">
      <div class="section-head"><h2 id="picks-title">{esc(g['books_heading'])}</h2>{('<p>' + esc(g['books_intro']) + '</p>') if g.get('books_intro') else ''}</div>
{cards_html}
    </div>
  </section>"""
    if g.get("cards_inline"):  # every book already has a card in its own section
        picks_html = ""
    faq_html = f"""      <div class="faq">
        <h2 id="faq">Questions readers ask</h2>
{faq}
      </div>"""
    body_text = chr(10).join(sections)
    if g.get("article_first"):  # an explainer: the answer first, then the books
        middle = f"""  <section class="section" style="padding-top:0">
    <div class="wrap narrow gbody">
{body_text}
    </div>
  </section>
{more_html}
{picks_html}
  <section class="section">
    <div class="wrap narrow gbody">
{faq_html}
    </div>
  </section>"""
    else:
        middle = f"""{picks_html}
{more_html}
  <section class="section">
    <div class="wrap narrow gbody">
{body_text}
{faq_html}
    </div>
  </section>"""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(g['title'])}</title>
<meta name="description" content="{esc(g['desc'])}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="Emma Velott">
<meta property="og:title" content="{esc(g['title'])}">
<meta property="og:description" content="{esc(g['desc'])}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{share_img}">
<meta name="twitter:card" content="summary_large_image">
{head_assets('../')}
{GUIDE_CSS}
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
{site_header('../')}
<main id="main">
  <div class="wrap">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="../">Home</a><span>&#8250;</span><a href="../{GUIDES_SLUG}/">Reading Guides</a><span>&#8250;</span>{esc(g['h1'])}</nav>
  </div>
  <section class="section" style="padding-top:36px">
    <div class="wrap narrow gbody">
      <div class="ghero">
        <div>
          <span class="kicker">{esc(g['kicker'])}</span>
          <h1 style="font-size:clamp(36px,4.6vw,52px)">{esc(g['h1'])}</h1>
        </div>
      </div>
      <p class="glead" style="margin-top:22px">{esc(g['lead'])}</p>
{lead_more}
{jump}
{gossip}
    </div>
  </section>
{middle}
  <section class="section" style="padding-top:0">
    <div class="wrap narrow">
      {signup_box(g["slug"][:10], "../")}
      <h2 style="font-size:26px;margin:40px 0 10px">More reading guides</h2>
      <ul class="glist">{other_links}</ul>
    </div>
  </section>
</main>
{site_footer('../')}
{TICK_JS}
</body>
</html>
"""


HERO_QUIZ = """      <section class="quiz" aria-labelledby="quiz-title">
        <span class="kicker">A highly scientific diversion</span>
        <h2 id="quiz-title" style="font-size:32px;margin-bottom:6px">Which Regency hero should you marry?</h2>
        <p style="margin:0 0 18px;color:var(--ink-soft)">Eight questions, twelve eligible gentlemen and no chaperone. Your mother need never know.</p>
        <p><a class="btn btn-primary" href="../regency-romance-quiz/">Take the quiz</a> <a class="btn btn-green" href="../regency-name-generator/">Find your Regency name</a></p>
      </section>"""


def build_guides_hub():
    url = f"{SITE}/{GUIDES_SLUG}/"
    title = "Clean Regency Romance Reading Guides | Emma Velott"
    desc = "Witty guides to clean Regency romance. Books like Bridgerton, Georgette Heyer and Jane Austen, plus marriage of convenience, scarred and grumpy dukes."
    cards = "\n".join(f"""      <article>
        <h2><a href="../{g['slug']}/">{esc(g['h1'])}</a></h2>
        <p>{esc(g['desc'])}</p>
        <a class="more-link" href="../{g['slug']}/">Read the guide</a>
      </article>""" for g in GUIDES)
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "name": "Reading Guides", "url": url, "description": desc,
         "mainEntity": {"@type": "ItemList", "itemListElement": [
             {"@type": "ListItem", "position": i + 1, "url": f"{SITE}/{g['slug']}/", "name": g["h1"]} for i, g in enumerate(GUIDES)]}},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": "Reading Guides", "item": url}]}]}
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Emma Velott">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}/covers/{BOOKS[0]['slug']}.jpg">
{head_assets('../')}
{GUIDE_CSS}
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
{site_header('../')}
<main id="main">
  <div class="wrap">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="../">Home</a><span>&#8250;</span>Reading Guides</nav>
  </div>
  <section class="section" style="padding-top:36px">
    <div class="wrap">
      <div class="section-head">
        <span class="kicker">Find your next Regency romance</span>
        <h1 style="font-size:clamp(36px,4.6vw,52px)">Reading Guides</h1>
        <p>A small and entirely unreliable almanac of the tropes we love best, written with a raised eyebrow and a fresh pot of tea. Pick your poison, or let the quiz below pick it for you.</p>
      </div>
      <div class="ghub">
{cards}
      </div>
{HERO_QUIZ}
    </div>
  </section>
</main>
{site_footer('../')}
</body>
</html>
"""


def build_404():
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Page not found | Emma Velott</title>
<meta name="robots" content="noindex">
{head_assets('/')}
</head>
<body>
{site_header('/')}
<main id="main" class="section" style="text-align:center">
  <div class="wrap narrow">
    <h1 style="font-size:42px;margin-bottom:12px">This page has wandered off</h1>
    <p>Perhaps it eloped. The books, at least, are right where you left them.</p>
    <p style="margin-top:24px"><a class="btn btn-primary" href="/">Back to the books</a></p>
  </div>
</main>
{site_footer('/')}
</body>
</html>
"""


def build_simple(title, h1, body):
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} | Emma Velott</title>
<meta name="robots" content="noindex">
{head_assets('../')}
</head>
<body>
{site_header('../')}
<main id="main" class="section" style="text-align:center">
  <div class="wrap narrow">
    <h1 style="font-size:clamp(34px,4.4vw,46px);margin-bottom:14px">{h1}</h1>
{body}
    <p style="margin-top:28px"><a class="btn btn-primary" href="../books/">Browse the books</a></p>
  </div>
</main>
{site_footer('../')}
</body>
</html>
"""


FREE_SLUG = "free-christmas-novella"


def build_free_page():
    """Lead-magnet landing page for Pinterest and other organic traffic: one offer, one form."""
    url = f"{SITE}/{FREE_SLUG}/"
    title = f"Free Clean Regency Christmas Novella: {FREE_BOOK_TITLE} | Emma Velott"
    desc = f"Get {FREE_BOOK_TITLE}, a clean Regency Christmas romance novella by Emma Velott, free when you join her reader list. EPUB and PDF, works on Kindle."
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:image" content="{SITE}/covers/twelve-days-to-teach-a-marquess.jpg">
{head_assets('../')}
</head>
<body>
{site_header('../')}
<main id="main" class="section">
  <div class="wrap narrow" style="text-align:center">
    <a href="../twelve-days-to-teach-a-marquess/"><img src="../covers/twelve-days-to-teach-a-marquess.jpg" width="500" height="800" fetchpriority="high" alt="{esc(FREE_BOOK_TITLE)} by Emma Velott" style="width:min(260px,62vw);height:auto;border-radius:6px;box-shadow:0 14px 34px rgba(0,0,0,.25);margin:0 auto 22px;display:block"></a>
    <h1 style="font-size:clamp(32px,4.4vw,46px);margin-bottom:12px">A free Christmas romance, on me</h1>
    <p style="font-size:1.15em;max-width:560px;margin:0 auto 6px">Twelve days to turn a rake into a husband. The governess never planned on wanting the job herself.</p>
    <p style="max-width:560px;margin:0 auto 18px">A clean, closed-door Regency Christmas novella you can finish in one cosy evening. EPUB and PDF, and it works on Kindle too.</p>
    {signup_box("free", "../")}
  </div>
</main>
{site_footer('../')}
</body>
</html>
"""


TRACKER_SLUG = "free-reading-tracker"


def build_tracker_page():
    """Lead-magnet landing page for the printable 2027 reading tracker."""
    url = f"{SITE}/{TRACKER_SLUG}/"
    title = "Free Printable 2027 Reading Tracker and Romance Reading Challenge | Emma Velott"
    desc = "A free printable 2027 reading tracker for romance readers: 52 book spines to colour in, a monthly Regency romance reading challenge and trope bingo. Free when you join Emma Velott's reader list."
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:image" content="{SITE}/free/tracker-preview.png">
{head_assets('../')}
</head>
<body>
{site_header('../')}
<main id="main" class="section">
  <div class="wrap narrow" style="text-align:center">
    <img src="../free/tracker-preview.png" width="1632" height="2112" fetchpriority="high" alt="Printable 2027 reading tracker with 52 book spines to colour in" style="width:min(320px,74vw);height:auto;border-radius:6px;box-shadow:0 14px 34px rgba(0,0,0,.18);margin:0 auto 22px;display:block">
    <h1 style="font-size:clamp(32px,4.4vw,46px);margin-bottom:12px">Your free 2027 reading tracker</h1>
    <p style="font-size:1.15em;max-width:560px;margin:0 auto 6px">Colour in a spine for every book you finish, take on one Regency romance prompt a month, and play trope bingo all year.</p>
    <p style="max-width:560px;margin:0 auto 18px">Three printable pages, letter size. Join my reader list and it's yours, along with a free Christmas novella.</p>
    {signup_box("tracker", "../", "Get the tracker free")}
  </div>
</main>
{site_footer('../')}
</body>
</html>
"""


VALENTINES_SLUG = "free-regency-valentines"


def build_valentines_page():
    """Lead-magnet landing page for the printable Regency valentines."""
    url = f"{SITE}/{VALENTINES_SLUG}/"
    title = "Free Printable Regency Valentines for Book Lovers | Emma Velott"
    desc = "Eight free printable Regency valentine cards for book lovers, sweethearts and friends: witty lines, pretty frames, four to a page. Free when you join Emma Velott's reader list."
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:image" content="{SITE}/free/valentines-preview.jpg">
{head_assets('../')}
</head>
<body>
{site_header('../')}
<main id="main" class="section">
  <div class="wrap narrow" style="text-align:center">
    <img src="../free/valentines-preview.jpg" width="1632" height="2112" fetchpriority="high" alt="Printable Regency valentine cards with witty lines in pretty frames" style="width:min(320px,74vw);height:auto;border-radius:6px;box-shadow:0 14px 34px rgba(0,0,0,.18);margin:0 auto 22px;display:block">
    <h1 style="font-size:clamp(32px,4.4vw,46px);margin-bottom:12px">Free printable Regency valentines</h1>
    <p style="font-size:1.15em;max-width:560px;margin:0 auto 6px">Eight little cards with the kind of lines a Regency hero would only dare to write. Tuck one into a book, a lunchbox or a letter.</p>
    <p style="max-width:560px;margin:0 auto 18px">Print them on card stock, four to a page. Join my reader list and they're yours, along with a free Regency romance novella.</p>
    {signup_box("valentines", "../", "Get the valentines free")}
  </div>
</main>
{site_footer('../')}
</body>
</html>
"""


CONTACT_EMAIL = "connectwith.ea@gmail.com"
POLICY_SLUG = "refund-policy"


def build_policy_page():
    """Refunds and contact page. Merchant Center links to it as the return policy URL."""
    url = f"{SITE}/{POLICY_SLUG}/"
    title = "Refunds and Contact | Emma Velott"
    desc = "Emma Velott's refund policy for ebooks bought on emmavelott.com: full refunds within 14 days of purchase. How to get in touch."
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
{head_assets('../')}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
{site_header('../')}
<main id="main" class="section">
  <div class="wrap narrow">
    <h1 style="font-size:clamp(34px,4.4vw,46px);margin-bottom:14px">Refunds and contact</h1>
    <h2>Refund policy</h2>
    <p>Every book is an ebook in EPUB and PDF, emailed to you as soon as you pay. Nothing is posted, so there is no shipping charge and nothing to send back.</p>
    <p>If you are not happy with a purchase, for any reason, you can ask for a full refund within 14 days of buying it. That covers single books and bundles alike.</p>
    <p>To ask for one, email <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a> with the email address you bought with and the title of the book or bundle. You can also reply to your Gumroad receipt. Payments go through Gumroad, so the refund goes back to the card or PayPal account you paid with.</p>
    <h2>Download trouble</h2>
    <p>If your email hasn't arrived, look in your spam or promotions folder first, or use the "Already bought this? Get your download link" option on the book's Gumroad page. If that doesn't work, email me and I will send the files myself.</p>
    <h2>Contact</h2>
    <p>Email <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>, or send a message on <a href="https://www.instagram.com/emmavelott/" target="_blank" rel="noopener">Instagram</a>. I read everything and usually reply within a couple of days.</p>
    <p style="margin-top:28px"><a class="btn btn-primary" href="../books/">Browse the books</a></p>
  </div>
</main>
{site_footer('../')}
</body>
</html>
"""


CONTACT_SLUG = "contact"


def build_contact_page():
    """Contact page with the official author email (Goodreads Author Program checks for it)."""
    url = f"{SITE}/{CONTACT_SLUG}/"
    title = "Contact Emma Velott"
    desc = "Get in touch with Emma Velott, author of clean Regency romance. Email connectwith.ea@gmail.com for reader questions, review copies, media and book orders."
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
{head_assets('../')}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
{site_header('../')}
<main id="main" class="section">
  <div class="wrap narrow">
    <h1 style="font-size:clamp(34px,4.4vw,46px);margin-bottom:14px">Contact Emma</h1>
    <p>I love hearing from readers. Whether you have a question about one of the books, trouble with a download, a review copy request or a media enquiry, the best way to reach me is by email.</p>
    <p style="font-size:1.15em;margin:22px 0"><strong>Email</strong><br><a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a></p>
    <p>You can also send me a message on <a href="https://www.instagram.com/emmavelott/" target="_blank" rel="noopener">Instagram</a> or <a href="{FACEBOOK}" target="_blank" rel="noopener">Facebook</a>. I read everything and usually reply within a couple of days.</p>
    <p>Looking for a refund or a lost download link? The <a href="../{POLICY_SLUG}/">refund page</a> explains how it works.</p>
    <p style="margin-top:28px"><a class="btn btn-primary" href="../books/">Browse the books</a></p>
  </div>
</main>
{site_footer('../')}
</body>
</html>
"""


WTB_SLUG = "where-to-buy"
WTB_LINES = {
    "a-jilted-bride-for-the-battle-scarred-duke": "A scarred duke and the vicar’s daughter who was jilted at a ball",
    "a-fiery-widow-for-the-cold-duke": "A grumpy duke and the housekeeper who answers back",
    "the-rakish-viscounts-pretend-wife": "A fake marriage at a snowbound inn",
}


def build_where_to_buy_page():
    """Link-in-bio page for Instagram: direct buy button first, then Apple Books, Barnes & Noble and Kobo."""
    url = f"{SITE}/{WTB_SLUG}/"
    title = "Where to Buy Emma Velott's Books | Direct, Apple Books, Barnes & Noble, Kobo"
    desc = "Buy Emma Velott's clean Regency romances directly from the author, or find them on Apple Books, Barnes & Noble and Kobo."
    cards = ""
    for slug, line in WTB_LINES.items():
        b = next(x for x in BOOKS if x["slug"] == slug)
        name = esc(b["title"])
        logos = [("wtb-apple", b.get("apple"), "apple-books.png", 267, 101, "Get it on Apple Books"),
                 ("wtb-bn", b.get("bn"), "barnes-noble.png", 568, 48, "Barnes & Noble"),
                 ("wtb-kobo", b.get("kobo"), "rakuten-kobo.png", 1062, 254, "Rakuten Kobo")]
        stores = "".join(f'<a class="{c}" href="{esc(u)}" target="_blank" rel="noopener" aria-label="{name}: {esc(a)}">'
                         f'<img src="/store-logos/{f}" width="{w}" height="{h}" alt="{esc(a)}"></a>' for c, u, f, w, h, a in logos if u)
        cards += f"""
    <section class="wtb-book">
      <div class="wtb-top">
        <a href="../{slug}/"><img src="../covers/{slug}.jpg" width="500" height="800" alt="{cover_alt(b)}"></a>
        <div><h2><a href="../{slug}/">{name}</a></h2><p>{line}</p></div>
      </div>
      <a class="wtb-buy" href="{b['buy']}" aria-label="Buy {name} direct from Emma">Buy direct from Emma</a>
      <div class="stores wtb-stores">{stores}</div>
    </section>"""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:title" content="Where to buy Emma Velott's books">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}/covers/a-jilted-bride-for-the-battle-scarred-duke.jpg">
{head_assets('../')}
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,500;0,600;1,500&display=swap">
</head>
<body class="wtb">
<header class="wtb-head"><div><div>
  <a href="../">Emma Velott</a>
  <h1>Where to buy<br>my books</h1>
</div></div></header>
<main id="main">
    <p class="wtb-intro">Buy directly from me, or from the store you already use.</p>{cards}
    <section class="wtb-more">
      <h2>My nine winter novellas</h2>
      <a href="../{WHIT_SLUG}/">The Whitlock Brothers</a>
      <a href="../{HOLLY_SLUG}/">The Hollybourne novellas</a>
    </section>
    <p class="wtb-note">Books bought from me read on Kindle, Kobo, iPad or phone.</p>
</main>
</body>
</html>
"""


PRIVACY_SLUG = "privacy-policy"


def build_privacy_page():
    """Plain-English privacy policy, linked from every footer."""
    url = f"{SITE}/{PRIVACY_SLUG}/"
    title = "Privacy Policy | Emma Velott"
    desc = "How emmavelott.com handles your information: newsletter sign-ups, ebook purchases through Gumroad, cookies, analytics and advertising tags."
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
{head_assets('../')}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
{site_header('../')}
<main id="main" class="section">
  <div class="wrap narrow">
    <h1 style="font-size:clamp(34px,4.4vw,46px);margin-bottom:14px">Privacy policy</h1>
    <p><em>Last updated 2 December 2026</em></p>
    <p>This website, emmavelott.com, belongs to the author Emma Velott. I sell my ebooks here as an individual writer, not as a company. This page explains what information the site collects, why, and what you can do about it. If anything here is unclear, email <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a> and I will answer you myself.</p>

    <h2>If you join my newsletter</h2>
    <p>When you sign up, I receive your email address. It is stored with Gumroad, which I use to sell my books and send my reader emails, and I use it only to send you news about my books, free reader gifts and the occasional offer. Every email has an unsubscribe link, and once you use it you won't hear from me again.</p>

    <h2>If you buy a book</h2>
    <p>Checkout and payment are handled by Gumroad. I never see or store your card or PayPal details. Gumroad shares your name, email address, country and what you bought with me, so I can send your ebook, help if a download goes wrong and handle refunds. Gumroad's own <a href="https://gumroad.com/privacy" target="_blank" rel="noopener">privacy policy</a> covers how it treats your payment information.</p>
    <p>To understand which of my adverts and pages actually lead to sales, the site adds a few tracking details to the buy button, such as which advert brought you here. When a sale goes through, a small private service I run passes the order details to Google Analytics and Meta so the sale can be credited to the right advert. Your email address is only ever passed on in scrambled (hashed) form, which advertising services use to match a sale without seeing the address itself.</p>

    <h2>Cookies, analytics and advertising</h2>
    <p>Like most websites, this one uses cookies and similar tools. They help me see how readers use the site and whether my adverts work.</p>
    <ul>
      <li><strong>Google Analytics</strong> counts visits and shows which pages are read most and where visitors come from. It does not tell me who you are.</li>
      <li><strong>The Meta pixel</strong> (Facebook and Instagram) records visits, newsletter sign-ups and purchases, so I can measure my adverts on those apps and show them to readers likely to enjoy my books. With automatic advanced matching switched on, details you type into forms on this site, such as your email address, are scrambled (hashed) before they leave your browser and are used by Meta only for matching.</li>
      <li>If I run adverts on other platforms, such as Microsoft (Bing) or Pinterest, their measuring tags may be used in the same way.</li>
      <li>The site also remembers, on your own device, which advert or page brought you here for up to seven days, so a later purchase can be credited correctly.</li>
    </ul>
    <p>You can block or delete cookies in your browser settings, and the site will still work. You can also control how Meta and Google use your information for adverts in your <a href="https://accountscenter.facebook.com/ad_preferences" target="_blank" rel="noopener">Meta ad preferences</a> and <a href="https://myadcenter.google.com/" target="_blank" rel="noopener">Google My Ad Center</a>.</p>

    <h2>Who else sees your information</h2>
    <p>I don't sell your information, and I don't share it with anyone apart from the services named on this page, which help me run the site, send emails, take payments and measure adverts. Each of them handles your data under its own privacy policy.</p>

    <h2>How long I keep it</h2>
    <p>Newsletter details are kept until you unsubscribe or ask me to delete them. Purchase records are kept for as long as I need them for downloads, refunds and my own accounts.</p>

    <h2>Your choices</h2>
    <p>You can ask me what information I hold about you, ask me to correct it or ask me to delete it, at any time. Just email <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>. Depending on where you live, for example in the UK, the EU or some US states, you may have further legal rights over your data, and I will honour them.</p>

    <h2>Children</h2>
    <p>This site and my books are meant for adult readers, and I don't knowingly collect information from anyone under 16.</p>

    <h2>Changes</h2>
    <p>If I change how the site handles information, I will update this page and the date at the top.</p>

    <p style="margin-top:28px"><a class="btn btn-primary" href="../books/">Browse the books</a></p>
  </div>
</main>
{site_footer('../')}
</body>
</html>
"""


def build_merchant_feed():
    """Google Merchant Center product file, served at /merchant-feed.tsv and fetched daily.
    Lists the products Google's website scan missed: the six-book sets, the twelve-book set
    the single Whitlock Brothers books and the audiobooks. The other singles and three-book sets
    are kept by hand in Merchant Center."""
    cols = ["id", "title", "description", "link", "image_link", "availability", "price",
            "brand", "condition", "identifier_exists"]
    rows = []
    if ALL_BUNDLE and HOLLY:
        rows.append([
            SET_SKU[ALL_SLUG], ALL_NAME + ": Six Clean Regency Romances",
            "Six clean Regency romances by Emma Velott in one ebook set: A Jilted Bride for the Battle-Scarred Duke, "
            "A Fiery Widow for the Cold Duke, The Rakish Viscount's Pretend Wife and the three Hollybourne Christmas Novellas. "
            "Three dukes, an earl, a marquess and a rakish viscount. Clean, closed-door romance with a happily ever after "
            "in every book. EPUB and PDF, DRM free, emailed instantly after purchase.",
            f"{SITE}/{ALL_SLUG}/", f"{SITE}/thumbs/{ALL_SLUG}.jpg", "in_stock", f"{ALL_PRICE:.2f} USD",
            "Emma Velott", "new", "no"])
    if WHIT:
        rows.append([
            SET_SKU[WHIT_SLUG], WHIT_NAME + ": All Six Clean Regency Christmas Romances",
            "All six Whitlock Brothers Christmas romances by Emma Velott in one ebook set: " + ", ".join(b["title"] for b in WHIT) + ". "
            "Three brothers and three officers, six love stories. Clean, closed-door Regency romance with a happily ever after "
            "in every book. EPUB and PDF, DRM free, emailed instantly after purchase.",
            f"{SITE}/{WHIT_SLUG}/", f"{SITE}/thumbs/{WHIT_SLUG}.jpg", "in_stock", f"{WHIT_PRICE:.2f} USD",
            "Emma Velott", "new", "no"])
        rows.append([
            SET_SKU[TWELVE_SLUG], "Clean Regency Romance Box Set: " + TWELVE_NAME,
            "Twelve clean Regency romances by Emma Velott in one ebook set: " + ", ".join(b["title"] for b in TWELVE) + ". "
            "Clean, closed-door romance with a happily ever after in every book. "
            "EPUB and PDF, DRM free, emailed instantly after purchase.",
            f"{SITE}/{TWELVE_SLUG}/", f"{SITE}/thumbs/{TWELVE_SLUG}.jpg", "in_stock", f"{TWELVE_PRICE:.2f} USD",
            "Emma Velott", "new", "no"])
        for n, b in enumerate(WHIT, 1):
            rows.append([
                b["sku"], f"{b['title']}: A Clean Regency Christmas Romance (Whitlock Brothers {n})",
                " ".join(b["blurb"]) + " EPUB and PDF ebook, DRM free, emailed instantly after purchase.",
                f"{SITE}/{b['slug']}/", f"{SITE}/covers/{b['slug']}.jpg", "in_stock", f"{float(b['price']):.2f} USD",
                "Emma Velott", "new", "no"])
    for b in BOOKS:
        if b.get("audiobook"):
            a = b["audiobook"]
            rows.append([
                a["sku"], f"{b['title']} Audiobook: A Clean Regency Christmas Romance",
                a["hook"] + " " + " ".join(a["blurb"]) + f" Audiobook, {a['length']}. M4B and MP3 files, DRM free, emailed instantly after purchase.",
                f"{SITE}/{b['slug']}/audiobook/", f"{SITE}/audio/{b['slug']}-audiobook.jpg", "in_stock", f"{float(a['price']):.2f} USD",
                "Emma Velott", "new", "no"])
    assert not any(c in v for r in rows for v in r for c in "\t\n\r\""), "tab, line break or double quote in the merchant feed"
    return "\t".join(cols) + "\n" + "".join("\t".join(r) + "\n" for r in rows)


def fetch_covers():
    os.makedirs(os.path.join(OUT, "covers", "small"), exist_ok=True)
    for b in BOOKS:
        src = f"/tmp/{b['slug']}.src"
        dst = os.path.join(OUT, "covers", b["slug"] + ".jpg")
        local = os.path.join("covers", b["slug"] + ".jpg")
        if os.path.exists(local):
            src = local  # a cover kept in the repo takes priority over the Gumroad copy
        else:
            subprocess.run(["curl", "-fsSL", "https://public-files.gumroad.com/" + b["gumroad_cover_id"], "-o", src], check=True)
        subprocess.run(["convert", src, "-resize", "500x800^", "-gravity", "center", "-extent", "500x800",
                        "-strip", "-interlace", "Plane", "-sampling-factor", "4:2:0", "-quality", "80", dst], check=True)
        # a smaller copy for the wall of covers on the home page
        subprocess.run(["convert", dst, "-resize", "300x480", "-strip", "-interlace", "Plane", "-quality", "78",
                        os.path.join(OUT, "covers", "small", b["slug"] + ".jpg")], check=True)


def make_thumbs():
    """Square 1000x1000 Gumroad thumbnails (shown at checkout and in the library), served at /thumbs/.
    One per book, plus the-emma-velott-collection.jpg for the bundle."""
    d = os.path.join(OUT, "thumbs")
    os.makedirs(d, exist_ok=True)
    cov = lambda s: os.path.join(OUT, "covers", s + ".jpg")
    bg = ["-size", "1000x1000", "radial-gradient:#3c5c4f-#243a31"]
    shadow = ["(", "+clone", "-background", "black", "-shadow", "60x18+0+14", ")", "+swap",
              "-background", "none", "-layers", "merge", "+repage"]
    try:
        for b in BOOKS:
            subprocess.run(["convert", *bg, "(", cov(b["slug"]), "-resize", "x860", *shadow, ")",
                            "-gravity", "center", "-geometry", "+0-6", "-composite",
                            "-quality", "86", os.path.join(d, b["slug"] + ".jpg")], check=True)
        L, M, R = (cov(s) for s in BUNDLE_COVER_ORDER)
        side = lambda f, deg: ["(", f, "-resize", "x600", "-background", "none", "-rotate", str(deg), *shadow, ")"]
        subprocess.run(["convert", *bg,
                        *side(L, -9), "-gravity", "center", "-geometry", "-250+40", "-composite",
                        *side(R, 9), "-gravity", "center", "-geometry", "+250+40", "-composite",
                        "(", M, "-resize", "x700", *shadow, ")", "-gravity", "center", "-geometry", "+0+0", "-composite",
                        "-quality", "86", os.path.join(d, "the-emma-velott-collection.jpg")], check=True)
        if len(HOLLY) == 3:
            L, M, R = (cov(b["slug"]) for b in HOLLY)
            subprocess.run(["convert", *bg,
                            *side(L, -9), "-gravity", "center", "-geometry", "-250+40", "-composite",
                            *side(R, 9), "-gravity", "center", "-geometry", "+250+40", "-composite",
                            "(", M, "-resize", "x700", *shadow, ")", "-gravity", "center", "-geometry", "+0+0", "-composite",
                            "-quality", "86", os.path.join(d, HOLLY_SLUG + ".jpg")], check=True)
        if len(WHIT) == 6:  # the six Whitlock covers in a 3 x 2 grid
            cmd = ["convert", *bg]
            for i, b in enumerate(WHIT):
                cmd += ["(", cov(b["slug"]), "-resize", "250x400!", *shadow, ")", "-gravity", "NorthWest",
                        "-geometry", f"+{95 + (i % 3) * 280 - 36}+{85 + (i // 3) * 430 - 22}", "-composite"]
            subprocess.run(cmd + ["-quality", "86", os.path.join(d, WHIT_SLUG + ".jpg")], check=True)
        if len(TWELVE) == 12:  # all twelve covers in a 4 x 3 grid
            cmd = ["convert", *bg]
            for i, b in enumerate(WHIT + CORE + HOLLY):
                cmd += ["(", cov(b["slug"]), "-resize", "190x304!", *shadow, ")", "-gravity", "NorthWest",
                        "-geometry", f"+{96 + (i % 4) * 206 - 36}+{36 + (i // 4) * 320 - 22}", "-composite"]
            subprocess.run(cmd + ["-quality", "86", os.path.join(d, TWELVE_SLUG + ".jpg")], check=True)
        if ALL_BUNDLE and HOLLY:  # all six covers in a 3 x 2 grid
            cmd = ["convert", *bg]
            for i, s in enumerate(ALL_COVER_ORDER):
                cmd += ["(", cov(s), "-resize", "250x400!", *shadow, ")", "-gravity", "NorthWest",
                        "-geometry", f"+{95 + (i % 3) * 280 - 36}+{85 + (i // 3) * 430 - 22}", "-composite"]
            subprocess.run(cmd + ["-quality", "86", os.path.join(d, ALL_SLUG + ".jpg")], check=True)
    except Exception as e:
        print("thumbnail generation skipped:", e)


def make_icons():
    """PNG/ICO versions of favicon.svg for phones and older browsers."""
    try:
        bg = ["-background", "none"]
        subprocess.run(["convert", *bg, "-density", "600", "favicon.svg", "-resize", "180x180",
                        "-gravity", "center", "-background", "#f8f3e9", "-extent", "180x180",
                        os.path.join(OUT, "apple-touch-icon.png")], check=True)
        subprocess.run(["convert", *bg, "-density", "300", "favicon.svg", "-define",
                        "icon:auto-resize=48,32,16", os.path.join(OUT, "favicon.ico")], check=True)
    except Exception as e:
        print("icon conversion skipped:", e)


def write(path, text):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    open(path, "w", encoding="utf-8").write(text)


# ---------- reading order ----------

ORDER_SLUG = "books-in-order"

ORDER_FAQ = [
    ("What order should I read Emma Velott's books in?",
     "Each book has its own couple and its own happily-ever-after, so you can start anywhere. For The Whitlock Brothers, read Books One to Six in order to follow the family. The Hollybourne novellas read best as Earl, Duke, Marquess. The three Regency romances are standalones."),
    ("Do I have to read The Whitlock Brothers in order?",
     "No, every book stands alone. Books One to Three follow the three Whitlock brothers over one snowed-in Christmas at Averley, and Books Four to Six follow officers from the Captain's old regiment, so reading in order gives you the family cameos and the gossip sheet as they unfold."),
    ("How many books are in The Whitlock Brothers series?",
     "Six. The Duke Hates Christmas, The Rake Loves Christmas, The Captain Comes Home for Christmas, The Major Stops a Christmas Elopement, The Lieutenant Courts His Wife for Christmas and The Surgeon Proposes by Christmas."),
    ("Are Emma Velott's books clean?",
     "Yes. Every book is a clean, closed-door Regency romance with no explicit scenes."),
]


def build_order_page():
    url = f"{SITE}/{ORDER_SLUG}/"
    title = "Emma Velott Books in Order: Whitlock Brothers and Hollybourne"
    desc = "Every Emma Velott book in reading order, including The Whitlock Brothers series and The Hollybourne Christmas Novellas, with a free first chapter for each."

    def row(n, b):
        num = f'<span class="onum">{n}</span>' if n else ""
        sample = f' &#183; <a href="../{b["slug"]}/sample/">Free first chapter</a>' if b["slug"] in SAMPLES else ""
        return f"""        <li class="orow">
          {num}<a href="../{b['slug']}/"><img src="../covers/{b['slug']}.jpg" width="500" height="800" loading="lazy" decoding="async" alt="{cover_alt(b)}"></a>
          <div>
            <h3><a href="../{b['slug']}/">{esc(b['title'])}</a></h3>
            <p class="subtitle">{esc(b['subtitle'])}</p>
            <p>{esc(b['short'])}</p>
            <p class="small"><a href="../{b['slug']}/">Details and buy</a>{sample}</p>
          </div>
        </li>"""

    whit = "\n".join(row(i + 1, x) for i, x in enumerate(WHIT))
    holly = "\n".join(row(i + 1, x) for i, x in enumerate(HOLLY))
    core = "\n".join(row("", x) for x in CORE)
    lists = [("The Whitlock Brothers", WHIT), ("The Hollybourne Christmas Novellas", HOLLY), ("Standalone Regency romances", CORE)]
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "name": "Emma Velott Books in Order", "url": url, "description": desc, "dateModified": TODAY,
         "author": {"@id": SITE + "/#emma"}},
        *[{"@type": "ItemList", "name": name, "itemListOrder": "https://schema.org/ItemListOrderAscending",
           "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{SITE}/{x['slug']}/", "name": x["title"]}
                               for i, x in enumerate(items)]} for name, items in lists if items],
        {"@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in ORDER_FAQ]},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": "Books in Order", "item": url}]}]}
    faq = "\n".join(f"        <details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>" for q, a in ORDER_FAQ)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Emma Velott">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}/covers/{WHIT[0]['slug'] if WHIT else CORE[0]['slug']}.jpg">
{head_assets('../')}
<style>
.olist{{list-style:none;margin:0;padding:0;display:grid;gap:18px}}
.orow{{display:grid;grid-template-columns:34px 96px 1fr;gap:16px;align-items:start;background:var(--card);border-radius:10px;padding:16px}}
.orow img{{width:100%;height:auto;border-radius:3px 6px 6px 3px;display:block}}
.orow h3{{font-size:22px;margin:0 0 2px}}
.orow h3 a{{color:inherit;text-decoration:none}}
.orow p{{margin:0 0 6px}}
.onum{{font-family:var(--display);font-size:30px;line-height:1;color:var(--claret);text-align:center}}
.olist.nonum .orow{{grid-template-columns:96px 1fr}}
.ojump{{display:flex;flex-wrap:wrap;gap:10px;justify-content:center;margin:18px 0 0}}
.ojump a{{border:2px solid var(--green);color:var(--green);background:#fffdf8;border-radius:8px;padding:10px 16px;font-weight:700;text-decoration:none}}
.ojump a:hover{{background:var(--green);color:#fffdf8}}
@media(max-width:560px){{.orow{{grid-template-columns:26px 72px 1fr;gap:12px;padding:12px}}.olist.nonum .orow{{grid-template-columns:72px 1fr}}.orow h3{{font-size:18px}}}}
</style>
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
{site_header('../')}
<main id="main">
  <div class="wrap">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="../">Home</a><span>&#8250;</span>Books in Order</nav>
  </div>
  <section class="section" style="padding-top:36px" aria-labelledby="order-title">
    <div class="wrap narrow">
      <div class="section-head">
        <span class="kicker">A reading order for every book</span>
        <h1 id="order-title" style="font-size:clamp(34px,4.4vw,48px)">Emma Velott Books in Order</h1>
        <p>Every book stands on its own, with its own couple and its own happily-ever-after, so you can begin wherever the cover catches your eye. If you like to do things properly, here is the order I'd read them in.</p>
        <div class="ojump"><a href="#whitlock">The Whitlock Brothers</a><a href="#hollybourne">Hollybourne</a><a href="#standalones">Standalones</a></div>
      </div>
    </div>
  </section>
  <section class="section" style="padding-top:0" id="whitlock" aria-labelledby="ow-title">
    <div class="wrap narrow">
      <h2 id="ow-title">The Whitlock Brothers series in order</h2>
      <p>Six linked Christmas romances. Books One to Three follow the three freckled Whitlock brothers over one snowed-in Christmas at Averley Park. Books Four to Six follow three officers from the Captain's old regiment, each over a Christmas of his own, with the Whitlocks never far away. <a href="../{WHIT_SLUG}/">Get all six in one set</a>.</p>
      <ol class="olist">
{whit}
      </ol>
    </div>
  </section>
  <section class="section" id="hollybourne" aria-labelledby="oh-title">
    <div class="wrap narrow">
      <h2 id="oh-title">The Hollybourne Christmas Novellas in order</h2>
      <p>Three short novellas set in one Yorkshire dale village between Christmas 1815 and Twelfth Night 1816. Each reads alone, though the village cameos land best in this order. <a href="../{HOLLY_SLUG}/">See the series and the three-book set</a>.</p>
      <ol class="olist">
{holly}
      </ol>
    </div>
  </section>
  <section class="section" id="standalones" aria-labelledby="os-title">
    <div class="wrap narrow">
      <h2 id="os-title">Standalone Regency romances</h2>
      <p>Two duke romances and a snowbound novella, readable in any order. <a href="../{BUNDLE_SLUG}/">Get all three together</a>.</p>
      <ul class="olist nonum">
{core}
      </ul>
    </div>
  </section>
  <section class="section" style="padding-top:0" aria-labelledby="ofaq-title">
    <div class="wrap narrow">
      <h2 id="ofaq-title">Questions</h2>
      <div class="faq">
{faq}
      </div>
      <p style="margin-top:22px;text-align:center"><a class="btn btn-primary" href="../{TWELVE_SLUG}/">Get all {len(TWELVE)} books in one set</a></p>
    </div>
  </section>
</main>
{site_footer('../')}
</body>
</html>
"""


# ---------- games: hero quiz and Regency name generator ----------

QUIZ_SLUG = "regency-romance-quiz"
NAMEGEN_SLUG = "regency-name-generator"

HEROES = {
 "ronan": ("a-jilted-bride-for-the-battle-scarred-duke", "Ronan Kingsford, Duke of Penwythe",
   "You want a man who has shut the whole world out, and a very good reason to make him open the gates. Ronan came home from the war with a hand that will not close and four rules that keep him upright, one of which is never to look in a mirror. You will have broken all four by the end of the month, and he will pretend to mind."),
 "alex": ("a-fiery-widow-for-the-cold-duke", "Alexander, Duke of Wrenwick",
   "You want a cold duke and the pleasure of thawing him. Alexander has frightened off every servant he ever had and eats breakfast alone at a table laid for one. Nobody has told him to his face what is wrong with him in years. You would be delighted to be the first."),
 "simon": ("the-rakish-viscounts-pretend-wife", "Simon Cathcart, the rakish viscount",
   "You want laughter, mischief and a man who is entirely incapable of mild attachment. Simon will steal your side of the bed, invent the whole history of your marriage for a nosy innkeeper's wife and declare it the most interesting thing that has ever happened to him."),
 "jules": ("twelve-days-to-keep-an-earl", "Jules Everleigh, Earl of Wintermere",
   "You want the boy who left the village laughing and came back a lord with something to prove. Jules will court you loudly in front of every cottage door for twelve days, and you will both insist it is only for show for at least eleven of them."),
 "graves": ("twelve-nights-to-trust-a-duke", "Mr. Graves of Thornleigh",
   "You want a tall, scarred, unshaven man who is far too well read for his station, and you would very much like to know why. He has the keys to the library and you have the eye for a forgery. Somewhere in the stacks is a secret he is keeping about himself."),
 "felix": ("twelve-days-to-teach-a-marquess", "Felix Danvers, Marquess of Stratton",
   "You want a charmer who has never meant a word of it, until now. Felix can win a room in a minute and has twelve days to be betrothed or lose his grandmother's fortune. You would happily teach him a lesson or two, and he would be far too quick a pupil."),
 "gabriel": ("the-duke-hates-christmas", "Gabriel Whitlock, Duke of Averley",
   "You want a grump who has banned Christmas from his house and the satisfaction of proving him wrong. Gabriel has paid the carol singers to go away and moved the kissing bough to the stables. You would arrive with forty yards of red ribbon and a wager you fully intend to win."),
 "seb": ("the-rake-loves-christmas", "Lord Sebastian Whitlock",
   "You want the man who makes the whole table laugh and has never been taken seriously for an entire afternoon. Sebastian is likely to announce your engagement over the marmalade before asking you. Underneath the jokes is a secret he has kept for six winters, and he would only ever tell you."),
 "nat": ("the-captain-comes-home-for-christmas", "Captain Lord Nathaniel Whitlock",
   "You want a quiet man with a long memory. Nathaniel rides home after five years with a small girl, a dog called Major and a tin of letters he wrote to you and never posted. He has never had many words, so he spent all of them on paper."),
 "gideon": ("the-major-stops-a-christmas-elopement", "Major Gideon Thrale",
   "You want a spare, silent soldier who times the world by a battered silver watch and has not the smallest intention of letting you come along. You are coming along regardless. Somewhere between Shap Fell and the border he will stop checking the watch."),
 "kit": ("the-lieutenant-courts-his-wife-for-christmas", "Lieutenant Kit Hallam",
   "You want the most agreeable man in England, who would follow you home through the mud and carry hurdles at dawn to prove a point. Kit can charm a ballroom in a minute. Courting you properly will take him rather longer, and he is delighted about it."),
 "hugh": ("the-surgeon-proposes-by-christmas", "Dr. Hugh Calloway",
   "You want a tall, stooping surgeon in steel spectacles who answers every question correctly and has no idea how much you are noticing. Hugh will not court a woman for her house. He will, however, fix the kitchen pump, and then look at you for slightly too long."),
}

QUESTIONS = [
 ("Your ideal evening is spent", [
   ("by the fire with a good book and someone reading over your shoulder", ["graves", "hugh", "ronan"]),
   ("in a crowded ballroom where you know every single scandal", ["felix", "kit", "simon"]),
   ("snowed in somewhere wildly inconvenient with excellent company", ["simon", "gideon", "gabriel"]),
   ("at a village party with too many children and not nearly enough chairs", ["jules", "seb", "nat"])]),
 ("A gentleman insults you at a ball. You", [
   ("explain to him, at length and in front of his mother, exactly what is wrong with him", ["alex", "gabriel", "gideon"]),
   ("laugh, because he is clearly foxed and will be mortified by morning", ["seb", "kit", "simon"]),
   ("leave with your head high and never mention it again", ["ronan", "nat", "hugh"]),
   ("quietly arrange for him to sit beside the dullest guest at dinner", ["felix", "jules", "graves"])]),
 ("The quality you find most irresistible", [
   ("a man who scowls at everyone except you", ["alex", "gabriel", "gideon"]),
   ("a man who makes you laugh when you are trying very hard to be cross", ["seb", "simon", "kit"]),
   ("a man who has been through the wars and is still gentle", ["ronan", "nat", "hugh"]),
   ("a man who is far cleverer than he lets anyone see", ["graves", "felix", "jules"])]),
 ("Pick a Christmas tradition", [
   ("a kissing bough hung in the hall, rather too low", ["gabriel", "seb", "felix"]),
   ("the Twelfth Night cake, and finding the bean in your slice", ["jules", "graves", "kit"]),
   ("carol singers at the door and hot punch for everyone", ["nat", "hugh", "seb"]),
   ("a fire, a blanket and no visitors whatsoever", ["alex", "ronan", "gideon"])]),
 ("Your love letters would be", [
   ("written, rewritten and kept in a tin, never posted", ["nat", "ronan", "graves"]),
   ("short and to the point, signed with one initial", ["gideon", "alex", "hugh"]),
   ("three pages long, with jokes in the margins", ["seb", "kit", "simon"]),
   ("delivered in person, because writing is for cowards", ["gabriel", "jules", "felix"])]),
 ("Choose where your love story happens", [
   ("a grand house nobody has visited in years", ["ronan", "alex", "gabriel"]),
   ("a coaching inn in a snowstorm, with one room left", ["simon", "gideon", "graves"]),
   ("a windy house by the sea, or a farm in Shropshire", ["hugh", "kit", "nat"]),
   ("a Yorkshire village where everybody knows your business", ["jules", "felix", "seb"])]),
 ("Your fatal flaw, if you had one, which you don't", [
   ("far too proud to ask anybody for help", ["ronan", "alex", "gideon"]),
   ("saying yes to everything and everyone", ["kit", "seb", "jules"]),
   ("a list for every occasion, including this one", ["hugh", "graves", "nat"]),
   ("a sharp tongue that gets there before your good sense does", ["gabriel", "felix", "simon"])]),
 ("And how should he propose?", [
   ("badly, in the middle of an argument, and then properly at exactly the right moment", ["alex", "gabriel", "gideon"]),
   ("in the snow, in front of the whole village", ["jules", "seb", "kit"]),
   ("in a letter you have already read five times", ["nat", "ronan", "hugh"]),
   ("by making you believe it was your idea all along", ["simon", "felix", "graves"])]),
]

GAME_CSS = """<style>
.game{max-width:720px;margin:0 auto}
.gcard{background:var(--card);border-radius:12px;padding:30px 32px;box-shadow:0 1px 0 rgba(0,0,0,.04)}
.gprog{height:6px;background:#eadfca;border-radius:6px;overflow:hidden;margin:0 0 18px}
.gprog span{display:block;height:100%;width:0;background:var(--claret);transition:width .3s}
.gstep{font-size:14px;letter-spacing:.08em;text-transform:uppercase;color:var(--claret);font-weight:600;margin:0 0 6px}
.gq{font-family:var(--display);font-size:clamp(24px,3.4vw,30px);line-height:1.2;margin:0 0 18px}
.gopts{display:grid;gap:10px}
.gopts button{font:inherit;font-size:17px;text-align:left;background:#fffdf8;border:2px solid #d9c9a6;border-radius:10px;padding:14px 16px;cursor:pointer;color:var(--ink);line-height:1.4}
.gopts button:hover,.gopts button:focus-visible{border-color:var(--claret);background:#fff}
.gback{background:none;border:0;color:var(--ink-soft);text-decoration:underline;cursor:pointer;font:inherit;font-size:15px;margin-top:14px;padding:0}
.gres{display:grid;grid-template-columns:170px 1fr;gap:24px;align-items:start}
.gres img{width:100%;height:auto;border-radius:3px 6px 6px 3px;box-shadow:0 6px 18px rgba(0,0,0,.18)}
.gres h2{font-size:clamp(26px,3.6vw,34px);line-height:1.15;margin:4px 0 10px}
.gres .gbook{font-style:italic;color:var(--ink-soft);margin:0 0 12px}
.gbtns{display:flex;flex-wrap:wrap;gap:10px;margin:16px 0 8px}
.gbtns .btn{flex:1 1 180px}
.gshare{display:flex;flex-wrap:wrap;gap:14px;font-size:15px;margin-top:10px}
.gshare a,.gshare button{background:none;border:0;padding:0;color:var(--ink);text-decoration:underline;cursor:pointer;font:inherit;font-size:15px}
.gall{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:18px;margin-top:18px}
.gall article{background:var(--card);border-radius:10px;padding:16px;display:grid;grid-template-columns:70px 1fr;gap:14px;align-items:start}
.gall img{width:100%;height:auto;border-radius:2px 4px 4px 2px}
.gall h3{font-size:18px;margin:0 0 4px;line-height:1.25}
.gall p{font-size:15px;margin:0;color:var(--ink-soft)}
.gform{display:grid;gap:14px}
.gform label{font-weight:600;display:block;margin-bottom:6px}
.gform input,.gform select{font:inherit;font-size:18px;width:100%;padding:12px 14px;border:2px solid #d9c9a6;border-radius:10px;background:#fffdf8;color:var(--ink)}
.gname{font-family:var(--display);font-size:clamp(28px,4.6vw,42px);line-height:1.15;margin:6px 0 16px;text-align:center}
.gfacts{list-style:none;padding:0;margin:0 0 10px}
.gfacts li{padding:10px 0;border-top:1px solid #eadfca}
.gfacts b{display:block;font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:var(--claret)}
[hidden]{display:none!important}
@media(max-width:600px){.gcard{padding:22px 18px}.gres{grid-template-columns:1fr;text-align:center}.gres img{max-width:180px;margin:0 auto}.gbtns .btn{flex-basis:100%}.gshare{justify-content:center}}
</style>"""


def _game_page(slug, title, desc, h1, kicker, intro, body, ld_extra, og_image):
    url = f"{SITE}/{slug}/"
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "name": h1, "url": url, "description": desc, "dateModified": TODAY,
         "author": {"@id": SITE + "/#emma"}, "isPartOf": {"@id": SITE + "/#site"}},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": h1, "item": url}]}] + ld_extra}
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Emma Velott">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{og_image}">
<meta name="twitter:card" content="summary_large_image">
{head_assets('../')}
{GAME_CSS}
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
{site_header('../')}
<main id="main">
  <div class="wrap">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="../">Home</a><span>&#8250;</span>{esc(h1)}</nav>
  </div>
  <section class="section" style="padding-top:30px">
    <div class="wrap">
      <div class="section-head">
        <span class="kicker">{kicker}</span>
        <h1 style="font-size:clamp(32px,4.4vw,48px)">{esc(h1)}</h1>
        <p>{intro}</p>
      </div>
{body}
    </div>
  </section>
</main>
{site_footer('../')}
</body>
</html>
"""


def _faq_html(faq):
    items = "\n".join(f"        <details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>" for q, a in faq)
    return f"""      <div class="game" style="margin-top:46px">
        <h2 style="font-size:30px;margin-bottom:12px">Questions</h2>
        <div class="faq">
{items}
        </div>
      </div>"""


def _faq_ld(faq):
    return [{"@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}]


QUIZ_FAQ = [
    ("How does the Regency hero quiz work?",
     "Answer eight questions about your ideal evening, your temper and your taste in proposals. Each answer leans towards a few of Emma Velott's heroes, and the one you match most is your Regency husband."),
    ("Who are the heroes in the quiz?",
     "All twelve heroes of Emma Velott's clean Regency romances, from a battle-scarred duke and a cold duke to the Whitlock brothers, a silent major and a surgeon in steel spectacles."),
    ("Can I read about my hero?",
     "Yes. Every result links to the first chapter of that hero's book, free to read on this site."),
    ("Are the books clean?",
     "Yes. Every one is a clean, closed-door Regency romance with a happily-ever-after."),
]


def build_quiz_page():
    by_slug = {b["slug"]: b for b in BOOKS}
    heroes = {k: {"slug": s, "name": n, "text": t, "book": by_slug[s]["title"]} for k, (s, n, t) in HEROES.items()}
    qs = [{"q": q, "o": [{"t": t, "h": h} for t, h in opts]} for q, opts in QUESTIONS]
    cards = "\n".join(f"""        <article id="hero-{k}">
          <a href="../{s}/"><img src="../covers/{s}.jpg" width="500" height="800" loading="lazy" alt="{cover_alt(by_slug[s])}"></a>
          <div><h3>{esc(n)}</h3><p>From <a href="../{s}/">{esc(by_slug[s]['title'])}</a></p></div>
        </article>""" for k, (s, n, t) in HEROES.items())
    body = f"""      <div class="game" id="quiz">
        <div class="gcard" id="qbox">
          <div class="gprog" aria-hidden="true"><span id="qbar"></span></div>
          <p class="gstep" id="qstep">Question 1 of {len(QUESTIONS)}</p>
          <h2 class="gq" id="qtext" aria-live="polite">{esc(QUESTIONS[0][0])}</h2>
          <div class="gopts" id="qopts">{''.join(f'<button type="button">{esc(t)}</button>' for t, h in QUESTIONS[0][1])}</div>
          <button class="gback" id="qback" type="button" hidden>Go back a question</button>
        </div>
        <div class="gcard" id="rbox" hidden>
          <div class="gres">
            <a id="rcovera" href="#"><img id="rcover" src="" width="500" height="800" alt=""></a>
            <div>
              <p class="gstep">Your Regency husband is</p>
              <h2 id="rname"></h2>
              <p class="gbook">From <a id="rbook" href="#"></a></p>
              <p id="rtext"></p>
            </div>
          </div>
          <div class="gbtns">
            <a class="btn btn-primary" id="rsample" href="#">Read his first chapter free</a>
            <a class="btn btn-green" id="rdetails" href="#">See the book</a>
          </div>
          <div class="gshare">
            <a id="rpin" href="#" target="_blank" rel="noopener">Save to Pinterest</a>
            <a id="rfb" href="#" target="_blank" rel="noopener">Share on Facebook</a>
            <button type="button" id="rcopy">Copy link to my result</button>
            <button type="button" id="ragain">Take the quiz again</button>
          </div>
        </div>
      </div>
      <div class="game" style="margin-top:46px">
        <h2 style="font-size:30px;margin-bottom:6px">Meet all twelve heroes</h2>
        <p style="color:var(--ink-soft);margin:0">Dukes, rakes, soldiers and one surgeon in spectacles. Every one of them has a free first chapter, should you wish to inspect him more closely.</p>
        <div class="gall">
{cards}
        </div>
        <p style="margin-top:22px;text-align:center">Prefer to choose your own Regency identity? Try the <a href="../{NAMEGEN_SLUG}/">Regency name generator</a>, or see <a href="../books-in-order/">every book in order</a>.</p>
      </div>
{_faq_html(QUIZ_FAQ)}
<script>
(function(){{
var H={json.dumps(heroes, ensure_ascii=False)},Q={json.dumps(qs, ensure_ascii=False)},S="{SITE}";
var i=0,picks=[],$=function(id){{return document.getElementById(id)}};
function show(){{var q=Q[i];$('qstep').textContent='Question '+(i+1)+' of '+Q.length;$('qtext').textContent=q.q;
$('qbar').style.width=(i/Q.length*100)+'%';var o=$('qopts');o.innerHTML='';
q.o.forEach(function(a,j){{var b=document.createElement('button');b.type='button';b.textContent=a.t;b.onclick=function(){{picks[i]=j;i++;i<Q.length?show():finish()}};o.appendChild(b)}});
$('qback').hidden=i===0}}
$('qback').onclick=function(){{if(i>0){{i--;show()}}}};
function finish(){{var t={{}};picks.forEach(function(j,k){{Q[k].o[j].h.forEach(function(h){{t[h]=(t[h]||0)+1}})}});
var last=Q[Q.length-1].o[picks[Q.length-1]].h,best=null;
Object.keys(t).forEach(function(h){{if(best===null||t[h]>t[best]||(t[h]===t[best]&&last.indexOf(h)>-1&&last.indexOf(best)<0))best=h}});
result(best,true)}}
function result(k,fresh){{var h=H[k];if(!h)return;var u=S+'/{QUIZ_SLUG}/?hero='+k;
$('qbox').hidden=true;$('rbox').hidden=false;$('rname').textContent=h.name;$('rtext').textContent=h.text;
$('rbook').textContent=h.book;$('rbook').href='../'+h.slug+'/';$('rcovera').href='../'+h.slug+'/';
$('rcover').src='../covers/'+h.slug+'.jpg';$('rcover').alt='Cover of '+h.book+' by Emma Velott';
$('rsample').href='../'+h.slug+'/sample/';$('rdetails').href='../'+h.slug+'/';
$('rpin').href='https://www.pinterest.com/pin/create/button/?url='+encodeURIComponent(u)+'&media='+encodeURIComponent(S+'/covers/'+h.slug+'.jpg')+'&description='+encodeURIComponent('My Regency husband is '+h.name+'. Which hero would you marry? Take the quiz')
$('rfb').href='https://www.facebook.com/sharer/sharer.php?u='+encodeURIComponent(u);
$('rcopy').onclick=function(){{try{{navigator.clipboard.writeText(u);$('rcopy').textContent='Link copied'}}catch(e){{prompt('Copy this link',u)}}}};
try{{history.replaceState(null,'','?hero='+k)}}catch(e){{}}
$('rbox').scrollIntoView({{behavior:'smooth',block:'start'}});
if(fresh){{if(window.fbq)fbq('trackCustom','HeroQuiz',{{hero:k}});if(window.gtag)gtag('event','quiz_complete',{{hero:k}})}}}}
$('ragain').onclick=function(){{i=0;picks=[];$('rbox').hidden=true;$('qbox').hidden=false;try{{history.replaceState(null,'',location.pathname)}}catch(e){{}};show()}};
var m=location.search.match(/hero=([a-z]+)/);if(m&&H[m[1]]){{result(m[1],false);$('ragain').textContent='Take the quiz yourself'}}else show();
}})();
</script>"""
    return _game_page(QUIZ_SLUG, "Which Regency Hero Should You Marry? A Romance Reader Quiz",
                      "Take the Regency romance quiz and find out which of Emma Velott's twelve heroes you should marry, from scarred dukes to charming rakes. Free first chapter for every result.",
                      "Which Regency Hero Should You Marry?", "A quiz for romance readers",
                      f"Eight questions, twelve eligible gentlemen and absolutely no chaperone. Answer honestly and the quiz will tell you which of Emma's heroes is waiting at the end of your Season.",
                      body, _faq_ld(QUIZ_FAQ), f"{SITE}/covers/{BOOKS[0]['slug']}.jpg")


NAMEGEN = {
    "titles": ["Miss", "Lady", "The Honourable Miss", "Miss", "Lady", "Mrs."],
    "surnames": ["Ashcombe", "Wynstanley", "Thistlewood", "Merriforth", "Brackenbury", "Fennimore", "Ravenhill", "Pellingham",
                 "Hartwell", "Ormsby", "Castlemaine", "Fairweather", "Lockridge", "Winterbourne", "Aldermoor", "Quenby"],
    "estates": ["Larkspur Hall", "Ivyford Park", "Mistlecombe Abbey", "Hawthorn Court", "Swanmere", "Kestrel Grange", "Bramblecote",
                "Elderwick House", "Foxley Manor", "Thornhollow", "Rosemarket Hall", "Wintergate"],
    "talents": ["play the pianoforte loudly and with tremendous feeling", "paint watercolours of every sheep in the county",
                "can recite the entire peerage, scandals included", "embroider cushions with deeply sarcastic mottoes",
                "ride better than your brothers and say so at dinner", "keep the household accounts and terrify the butcher",
                "speak French, Italian and fluent disapproval", "write anonymous letters to the gossip sheets",
                "dance every dance and remember every partner's faults", "read three novels a week and hide them inside sermons"],
    "scandals": ["were seen waltzing twice in one evening with the same viscount", "were caught reading a novel in church",
                 "lost a curricle race to a duke and refused to pay up", "corrected a bishop's Latin at a dinner for twenty",
                 "vanished from a ball for exactly eleven minutes and will not say where", "laughed aloud during somebody else's proposal",
                 "climbed an apple tree for mistletoe in your second-best boots", "told a marquess his cravat was a disgrace, to his face",
                 "were snowed in at a coaching inn and have never explained the details", "sent a suitor's poetry back with corrections"],
    "seasons": ["The ton declares you a diamond, if a slightly chipped one.", "Three proposals by Easter, and you refused all three with relish.",
                "Your dance card fills in four minutes flat.", "You are the despair of every matchmaking mama in Mayfair.",
                "Almack's issues your voucher with visible reluctance.", "The gossip sheets mention you weekly, never kindly, always accurately.",
                "You are called an Original, which is not entirely a compliment.", "A duke asks you to dance and you are busy.",
                "You leave London in June with one ruined slipper and no regrets.", "The patronesses are watching you very closely indeed.",
                "Your Season begins quietly and ends in a snowstorm.", "Every gentleman you refuse goes on to write you a sonnet."],
}

NAMEGEN_FAQ = [
    ("How does the Regency name generator work?",
     "Type your first name and choose your birth month. The generator gives you a Regency title, a family seat, an accomplishment, a scandal and a hero from Emma Velott's books. The same name and month always give the same result, so you can share it."),
    ("Is it historically accurate?",
     "The titles, houses and scandals are made up for fun, though every one would have caused a stir in a Regency drawing room. Miss, Lady and The Honourable Miss were all real forms of address for young women of the period."),
    ("What is a Regency romance?",
     "A love story set in England during the Regency era, roughly 1811 to 1820. Emma Velott writes clean Regency romances, with closed doors and a happily-ever-after in every book."),
]


def build_namegen_page():
    by_slug = {b["slug"]: b for b in BOOKS}
    heroes = {k: {"slug": s, "name": n, "book": by_slug[s]["title"]} for k, (s, n, t) in HEROES.items()}
    months = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
    opts = "".join(f'<option value="{i}">{m}</option>' for i, m in enumerate(months))
    body = f"""      <div class="game">
        <form class="gcard gform" id="nform">
          <div><label for="nfirst">Your first name</label><input id="nfirst" name="n" autocomplete="given-name" maxlength="30" required placeholder="Charlotte"></div>
          <div><label for="nmonth">Your birth month</label><select id="nmonth" name="m">{opts}</select></div>
          <button class="btn btn-primary" type="submit" style="min-height:54px;font-size:18px">Reveal my Regency name</button>
        </form>
        <div class="gcard" id="nbox" hidden style="margin-top:18px">
          <p class="gstep" style="text-align:center">You shall be known as</p>
          <p class="gname" id="nname"></p>
          <ul class="gfacts">
            <li><b>Family seat</b><span id="nseat"></span></li>
            <li><b>Accomplishment</b><span id="ntalent"></span></li>
            <li><b>Your scandal</b><span id="nscandal"></span></li>
            <li><b>Your Season</b><span id="nseason"></span></li>
            <li><b>The gentleman who notices</b><span id="nhero"></span></li>
          </ul>
          <div class="gbtns">
            <a class="btn btn-primary" id="nsample" href="#">Read his first chapter free</a>
            <a class="btn btn-green" href="../{QUIZ_SLUG}/">Take the hero quiz</a>
          </div>
          <div class="gshare">
            <a id="npin" href="#" target="_blank" rel="noopener">Save to Pinterest</a>
            <a id="nfb" href="#" target="_blank" rel="noopener">Share on Facebook</a>
            <button type="button" id="ncopy">Copy link to my name</button>
          </div>
        </div>
      </div>
      <div class="game" style="margin-top:46px">
        <h2 style="font-size:30px;margin-bottom:10px">A short guide to Regency names</h2>
        <p>Young ladies of the Regency were addressed by their station. The eldest unmarried daughter of a family was simply Miss Surname, while her younger sisters took their first names as well, as in Miss Jane Bennet. The daughter of a duke, marquess or earl was Lady Firstname for life. The daughter of a viscount or baron was The Honourable, though only on letters and in the peerage, never aloud.</p>
        <p>Popular names of the period included Charlotte, Harriet, Caroline, Anne, Elizabeth, Georgiana and Louisa, with Prudence and Honor for the morally ambitious. Emma's own heroines include a Merry, an Honor, a Hetty and a Goldie, which tells you a good deal about their mothers.</p>
      </div>
{_faq_html(NAMEGEN_FAQ)}
<script>
(function(){{
var D={json.dumps(NAMEGEN, ensure_ascii=False)},H={json.dumps(heroes, ensure_ascii=False)},S="{SITE}",K=Object.keys(H);
var $=function(id){{return document.getElementById(id)}};
function hash(s){{var h=2166136261;for(var i=0;i<s.length;i++){{h^=s.charCodeAt(i);h=Math.imul(h,16777619)}}return h>>>0}}
function pick(a,s,salt){{return a[hash(s+'|'+salt)%a.length]}}
function cap(s){{return s.charAt(0).toUpperCase()+s.slice(1).toLowerCase()}}
function run(n,m,fresh){{n=cap(n.trim().replace(/[^A-Za-z\\u00C0-\\u024F' -]/g,'').slice(0,30));if(!n)return;var key=n.toLowerCase()+m;
var t=pick(D.titles,key,'t'),sn=pick(D.surnames,key,'s'),k=K[hash(key+'|h')%K.length],h=H[k];
var full=(t==='Mrs.'?'Mrs. '+n+' '+sn:t+' '+n+' '+sn);
$('nname').textContent=full;$('nseat').textContent=pick(D.estates,key,'e');$('ntalent').textContent='You '+pick(D.talents,key,'a')+'.';
$('nscandal').textContent='You '+pick(D.scandals,key,'c')+'.';$('nseason').textContent=D.seasons[m%12];
$('nhero').innerHTML='';var a=document.createElement('a');a.href='../'+h.slug+'/';a.textContent=h.name;$('nhero').appendChild(a);
$('nhero').appendChild(document.createTextNode(', from '+h.book+'.'));$('nsample').href='../'+h.slug+'/sample/';
var u=S+'/{NAMEGEN_SLUG}/?n='+encodeURIComponent(n)+'&m='+m;
$('npin').href='https://www.pinterest.com/pin/create/button/?url='+encodeURIComponent(u)+'&media='+encodeURIComponent(S+'/covers/'+h.slug+'.jpg')+'&description='+encodeURIComponent('My Regency name is '+full+'. Find yours with the Regency name generator');
$('nfb').href='https://www.facebook.com/sharer/sharer.php?u='+encodeURIComponent(u);
$('ncopy').onclick=function(){{try{{navigator.clipboard.writeText(u);$('ncopy').textContent='Link copied'}}catch(e){{prompt('Copy this link',u)}}}};
$('nbox').hidden=false;try{{history.replaceState(null,'','?n='+encodeURIComponent(n)+'&m='+m)}}catch(e){{}}
if(fresh){{$('nbox').scrollIntoView({{behavior:'smooth',block:'start'}});if(window.fbq)fbq('trackCustom','RegencyName');if(window.gtag)gtag('event','name_generated')}}}}
$('nform').addEventListener('submit',function(e){{e.preventDefault();run($('nfirst').value,+$('nmonth').value,true)}});
var p=new URLSearchParams(location.search);if(p.get('n')){{$('nfirst').value=p.get('n');$('nmonth').value=(+p.get('m')||0)%12;run(p.get('n'),(+p.get('m')||0)%12,false)}}
}})();
</script>"""
    return _game_page(NAMEGEN_SLUG, "Regency Name Generator: Find Your Regency Era Name and Title",
                      "Free Regency name generator. Enter your first name and birth month to get your Regency title, family seat, accomplishment, scandal and the hero who notices you.",
                      "Regency Name Generator", "What would the ton call you?",
                      "Enter your first name and birth month, and discover the name, title and scandal that would have followed you around every ballroom in Mayfair in 1815.",
                      body, _faq_ld(NAMEGEN_FAQ), f"{SITE}/covers/{BOOKS[1]['slug']}.jpg")


REDIRECTS = {
    "books/emma-velott-collection": f"{SITE}/{BUNDLE_SLUG}/",
    "l": SITE + "/",
}


def build_redirect(target):
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Moved | Emma Velott</title>
<link rel="canonical" href="{target}">
<meta name="robots" content="noindex">
<meta http-equiv="refresh" content="0; url={target}">
</head>
<body><p>This page has moved. <a href="{target}">Continue to the new page</a>.</p></body>
</html>
"""


def main():
    os.makedirs(OUT, exist_ok=True)
    if not os.environ.get("SKIP_COVERS"):
        fetch_covers()
    write(os.path.join(OUT, "index.html"), build_home())
    for b in BOOKS:
        write(os.path.join(OUT, b["slug"], "index.html"), build_book(b))
        if b["slug"] in SAMPLES:
            write(os.path.join(OUT, b["slug"], "sample", "index.html"), build_sample(b))
        if b.get("audiobook"):
            write(os.path.join(OUT, b["slug"], "audiobook", "index.html"), build_audiobook(b))
    write(os.path.join(OUT, BOOKS_SLUG, "index.html"), build_books_page())
    write(os.path.join(OUT, DUKE_SLUG, "index.html"), build_duke_page())
    write(os.path.join(OUT, XMAS_SLUG, "index.html"), build_xmas_page())
    write(os.path.join(OUT, ORDER_SLUG, "index.html"), build_order_page())
    write(os.path.join(OUT, QUIZ_SLUG, "index.html"), build_quiz_page())
    write(os.path.join(OUT, NAMEGEN_SLUG, "index.html"), build_namegen_page())
    if HOLLY:
        write(os.path.join(OUT, HOLLY_SLUG, "index.html"), build_holly_page())
    if ALL_BUNDLE and HOLLY:
        write(os.path.join(OUT, ALL_SLUG, "index.html"), build_all_page())
    write(os.path.join(OUT, BUNDLE_SLUG, "index.html"), build_collection_page())
    if WHIT:
        write(os.path.join(OUT, WHIT_SLUG, "index.html"), build_whit_page())
        write(os.path.join(OUT, BINGE_SLUG, "index.html"), build_binge_page())
        write(os.path.join(OUT, TWELVE_SLUG, "index.html"), build_twelve_page())
    write(os.path.join(OUT, POLICY_SLUG, "index.html"), build_policy_page())
    write(os.path.join(OUT, PRIVACY_SLUG, "index.html"), build_privacy_page())
    write(os.path.join(OUT, CONTACT_SLUG, "index.html"), build_contact_page())
    write(os.path.join(OUT, WTB_SLUG, "index.html"), build_where_to_buy_page())
    write(os.path.join(OUT, ABOUT_SLUG, "index.html"), build_about_page())
    write(os.path.join(OUT, "merchant-feed.tsv"), build_merchant_feed())
    for g in GUIDES:
        write(os.path.join(OUT, g["slug"], "index.html"), build_guide(g))
    if GUIDES:
        write(os.path.join(OUT, GUIDES_SLUG, "index.html"), build_guides_hub())
    write(os.path.join(OUT, "404.html"), build_404())
    # Old addresses Google still requests: send them on to the right page.
    for old_path, target in REDIRECTS.items():
        write(os.path.join(OUT, old_path, "index.html"), build_redirect(target))
    thanks_body = (
        "    <p>Thank you for joining Emma's readers. Here is your free book.</p>\n"
        f"    <p><a class=\"btn btn-primary\" href=\"{FREE_BOOK_URL}\">Get {FREE_BOOK_TITLE} free</a></p>\n"
        "    <p style=\"margin-top:18px\">And your printable 2027 reading tracker, with the monthly reading challenge and trope bingo:</p>\n"
        "    <p><a class=\"btn\" href=\"../free/emma-velott-2027-reading-tracker.pdf\" download>Download the reading tracker (PDF)</a></p>\n"
        "    <p style=\"margin-top:18px\">And your printable Regency valentines, eight cards to cut out and share:</p>\n"
        "    <p><a class=\"btn\" href=\"../free/emma-velott-regency-valentines.pdf\" download>Download the valentines (PDF)</a></p>\n"
        "    <p>The price shows as $0 at checkout. Gumroad emails you the EPUB and PDF straight away.</p>\n"
        "    <p style=\"margin-top:22px\">You'll also get a short email from Gumroad asking you to confirm you want Emma's news. Tap confirm and you're on the list. Can't see it? Have a look in your Promotions or Spam folder.</p>")
    write(os.path.join(OUT, "thanks", "index.html"), build_simple("Your free book", "Your free book is ready", thanks_body))
    write(os.path.join(OUT, "welcome", "index.html"), build_simple("Your free book", "Your free book is ready", thanks_body))
    write(os.path.join(OUT, FREE_SLUG, "index.html"), build_free_page())
    write(os.path.join(OUT, TRACKER_SLUG, "index.html"), build_tracker_page())
    write(os.path.join(OUT, VALENTINES_SLUG, "index.html"), build_valentines_page())
    if os.path.isdir("pins"):  # Pinterest pin images, served at /pins/
        shutil.copytree("pins", os.path.join(OUT, "pins"), dirs_exist_ok=True)
    if os.path.isdir("home-images"):  # pictures on the home page
        shutil.copytree("home-images", os.path.join(OUT, "home-images"), dirs_exist_ok=True)
    if os.path.isdir("guide-images"):  # pictures inside the reading guides
        shutil.copytree("guide-images", os.path.join(OUT, "guide-images"), dirs_exist_ok=True)
    if os.path.isdir("store-logos"):  # official shop logos beside the buy buttons
        shutil.copytree("store-logos", os.path.join(OUT, "store-logos"), dirs_exist_ok=True)
    if os.path.isdir("free"):  # free reader downloads (2027 reading tracker), served at /free/
        shutil.copytree("free", os.path.join(OUT, "free"), dirs_exist_ok=True)
    if os.path.isdir("audio"):  # audiobook samples and covers, served at /audio/
        shutil.copytree("audio", os.path.join(OUT, "audio"), dirs_exist_ok=True)
    shutil.copy("styles.css", OUT)
    shutil.copy("favicon.svg", OUT)
    js = open("bundle-upsell.js", encoding="utf-8").read()
    def _set(key, name, bundle, full, price, save, covers, books, title, body, title_all, three, solo=False, count="three"):
        return {"key": key, "solo": solo, "count": count, "name": name, "bundle": bundle, "full": f"{full:.2f}", "price": f"{price:.2f}", "save": str(save), "covers": covers,
                "books": {x["buy"].rstrip("/").rsplit("/l/", 1)[1]: {"slug": x["slug"], "title": x["title"], "price": float(x["price"])} for x in books},
                "copy": {"title": title, "body": body, "titleAll": title_all, "three": three,
                         "bodyAll": "Three Regency romances and three Christmas novellas in one set, this book included."}}
    sets = [_set("", "The Emma Velott Regency Collection", BUNDLE, BUNDLE_FULL, BUNDLE_PRICE, BUNDLE_SAVE, BUNDLE_COVER_ORDER, CORE,
                 "Why stop at one duke when you could have <em>all three love stories?</em>",
                 "Get all three Regency romances in one bundle, this book included.",
                 ALL_SLOGAN, "The three Regency romances")]
    if HOLLY:
        sets.append(_set("_holly", HOLLY_NAME, HOLLY_BUNDLE, HOLLY_FULL, HOLLY_PRICE, HOLLY_SAVE, [x["slug"] for x in HOLLY], HOLLY,
                         "Why stop at one when you could spend <em>all twelve days in Hollybourne?</em>",
                         "Get all three Hollybourne Christmas novellas in one set, this one included.",
                         ALL_SLOGAN, "The three Christmas novellas"))
    if WHIT:  # a Whitlock book is offered only its own six-book set
        sets.append(_set("_whit", WHIT_NAME, WHIT_BUNDLE, WHIT_FULL, WHIT_PRICE, WHIT_SAVE, [b["slug"] for b in WHIT], WHIT,
                         "Why stop at one Whitlock when you could have <em>all six love stories?</em>",
                         "Get all six Whitlock Brothers romances in one set, this book included. Six books for less than the price of four.",
                         "", "The six Whitlock Brothers romances", solo=True, count="six"))
    all_set = None
    if ALL_BUNDLE and HOLLY:
        all_set = {"name": ALL_NAME, "bundle": ALL_BUNDLE, "full": f"{ALL_FULL:.2f}", "price": f"{ALL_PRICE:.2f}", "save": str(ALL_SAVE),
                   "covers": ALL_COVER_ORDER, "line": "Three Regency romances and three Christmas novellas"}
    twelve = None
    if WHIT and ALL_BUNDLE and HOLLY:
        twelve = {"name": TWELVE_NAME, "bundle": TWELVE_BUNDLE, "full": f"{TWELVE_FULL:.2f}", "price": f"{TWELVE_PRICE:.2f}", "save": str(TWELVE_SAVE), "six": f"{ALL_PRICE:.2f}",
                  "sets": [ALL_BUNDLE, WHIT_BUNDLE], "covers": [WHIT[0]["slug"], CORE[0]["slug"], WHIT[1]["slug"], HOLLY[0]["slug"], WHIT[2]["slug"], CORE[1]["slug"]]}
    js = js.replace("__SETS__", json.dumps(sets, ensure_ascii=False)).replace("__ALL__", json.dumps(all_set, ensure_ascii=False)).replace("__TWELVE__", json.dumps(twelve, ensure_ascii=False))
    write(os.path.join(OUT, "bundle-upsell.js"), js)
    make_icons()
    if not os.environ.get("SKIP_COVERS"):
        make_thumbs()
    urls = [SITE + "/", f"{SITE}/{BOOKS_SLUG}/", f"{SITE}/{ORDER_SLUG}/", f"{SITE}/{QUIZ_SLUG}/", f"{SITE}/{NAMEGEN_SLUG}/", f"{SITE}/{DUKE_SLUG}/", f"{SITE}/{XMAS_SLUG}/", f"{SITE}/{FREE_SLUG}/", f"{SITE}/{TRACKER_SLUG}/", f"{SITE}/{VALENTINES_SLUG}/", f"{SITE}/{WTB_SLUG}/"] + ([f"{SITE}/{HOLLY_SLUG}/"] if HOLLY else []) + [f"{SITE}/{TWELVE_SLUG}/"] + ([f"{SITE}/{ALL_SLUG}/"] if ALL_BUNDLE and HOLLY else []) + ([f"{SITE}/{WHIT_SLUG}/"] if WHIT else []) + [f"{SITE}/{BUNDLE_SLUG}/", f"{SITE}/{ABOUT_SLUG}/", f"{SITE}/{CONTACT_SLUG}/", f"{SITE}/{POLICY_SLUG}/", f"{SITE}/{PRIVACY_SLUG}/"] + [f"{SITE}/{b['slug']}/" for b in BOOKS] + [f"{SITE}/{b['slug']}/sample/" for b in BOOKS if b["slug"] in SAMPLES] + [f"{SITE}/{b['slug']}/audiobook/" for b in BOOKS if b.get("audiobook")] + ([f"{SITE}/{GUIDES_SLUG}/"] if GUIDES else []) + [f"{SITE}/{g['slug']}/" for g in GUIDES]
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    sm += "".join(f"  <url><loc>{u}</loc><lastmod>{TODAY}</lastmod></url>\n" for u in urls)
    sm += "</urlset>\n"
    write(os.path.join(OUT, "sitemap.xml"), sm)
    write(os.path.join(OUT, "robots.txt"), f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")
    if os.path.exists("CNAME"):
        shutil.copy("CNAME", OUT)
    print("built home +", len(BOOKS), "book pages,", len(REVIEWS), "reviews")


if __name__ == "__main__":
    main()
