/* Bundle offer at checkout.
   When a reader clicks a single book's Gumroad buy link, show a short offer first with two
   choices: all six books (the Complete Emma Velott Collection) or the matching three-book
   bundle (the Emma Velott Regency Collection, or the Hollybourne Christmas set for a Hollybourne
   novella). Shown once per browser session, and shown again when a
   reader who already picked a different book (it is sitting in their Gumroad cart) picks
   another, because by then the bundle costs about the same or less than the singles.
   Pages marked data-offer="6-12" (OFFER_6_12 in build.py) offer all twelve or six books instead.
   "No thanks, just this book" carries on to the original checkout, and only then does the
   site's tracking (InitiateCheckout / begin_checkout) fire for that book.
   A reader who clicks a three-book set instead is offered all six books (once per session).
   Gumroad keeps earlier picks in its cart, so a reader could pay for the same book twice.
   See "Double-charge check" below for how that is caught.
   The __PLACEHOLDERS__ are filled in by build.py from books.json and the BUNDLE settings. */
(function () {
  // One entry per bundle: the Emma Velott Regency Collection and the Hollybourne Christmas set.
  // A single book is only ever offered the bundle it belongs to.
  var SETS = __SETS__;
  var ALL = __ALL__;   // the six-book set, offered beside every three-book bundle
  var TWELVE = __TWELVE__;   // the twelve-book set, offered to anyone buying a six-book set
  var ALL0 = ALL;      // Whitlock books are offered only their own set, so ALL is switched off for them
  var BUNDLE, FULL, PRICE, SAVE, COVERS, BOOKS, COPY, NAME, COUNT;
  var KEY, PICKS, DAY = 864e5, passthrough = false;
  function use(set) {
    BUNDLE = set.bundle; FULL = set.full; PRICE = set.price; SAVE = set.save; COVERS = set.covers; BOOKS = set.books; COPY = set.copy; NAME = set.name;
    KEY = 'ev_bundle_offer_seen' + set.key; PICKS = 'ev_picked_books' + set.key;
    COUNT = set.count || 'three'; ALL = set.solo ? null : ALL0;
  }
  use(SETS[0]);

  // Books this reader has already sent to Gumroad's cart (kept 30 days, like Gumroad's cart).
  function picks() {
    try {
      var p = JSON.parse(localStorage.getItem(PICKS) || '{}'), now = Date.now(), out = {};
      Object.keys(p).forEach(function (k) { if (now - p[k] < 30 * DAY && BOOKS[k]) out[k] = p[k]; });
      return out;
    } catch (e) { return {}; }
  }
  function remember(perm) { try { var p = picks(); p[perm] = Date.now(); localStorage.setItem(PICKS, JSON.stringify(p)); } catch (e) {} }
  function forget() { try { localStorage.removeItem(PICKS); } catch (e) {} }
  function perm(href) { var m = href.match(/gumroad\.com\/l\/([^/?#]+)/); return m ? m[1] : null; }
  function money(n) { return '$' + n.toFixed(2); }

  function seen() { try { return sessionStorage.getItem(KEY) === '1'; } catch (e) { return false; } }
  function markSeen() { try { sessionStorage.setItem(KEY, '1'); } catch (e) {} }

  // Keeps the ad's own utm_content (so a sale still shows which ad brought the reader)
  // and adds which offer was taken on the end: "--upsell-all6" or "--upsell-set3".
  function bundleUrl(fromHref, base, mark) {
    var u = new URL(base), ad = '';
    try {
      new URL(fromHref).searchParams.forEach(function (v, k) { if (/^utm_/.test(k)) u.searchParams.set(k, v); });
      ad = u.searchParams.get('utm_content') || '';
    } catch (e) {}
    u.searchParams.set('utm_content', (ad ? ad.slice(0, 80) + '--' : '') + mark);
    return u.toString();
  }

  // ---- Double-charge check ----
  // Every book or set sent to Gumroad's cart is remembered here (30 days, like the cart itself).
  // We can't see the cart, so a reader may have removed or already bought it: wording stays an "if".
  var CART = 'ev_sent_to_cart', WHAT = {};   // permalink -> {name, books: [permalinks], url}
  function put(url, name, keys) { WHAT[perm(url)] = { name: name, books: keys, url: url }; }
  (function () {
    var every = [], six = [];
    SETS.forEach(function (s) {
      var keys = Object.keys(s.books);
      keys.forEach(function (k) { WHAT[k] = { name: s.books[k].title, books: [k] }; });
      put(s.bundle, s.name, keys);
      every = every.concat(keys);
      if (!s.solo) six = six.concat(keys);
    });
    if (ALL0) put(ALL0.bundle, ALL0.name, six);
    if (TWELVE) put(TWELVE.bundle, TWELVE.name, every);
  })();
  // Links with a discount code on the end are the free novella, which costs nothing twice.
  function paidPerm(href) { return /\/l\/[^/?#]+\/[^/?#]+/.test(href) ? null : perm(href); }
  function sent() {
    try {
      var p = JSON.parse(localStorage.getItem(CART) || '{}'), now = Date.now();
      return Object.keys(p).filter(function (k) { return WHAT[k] && now - p[k] < 30 * DAY; });
    } catch (e) { return []; }
  }
  function within(a, b) { return WHAT[a].books.every(function (k) { return WHAT[b].books.indexOf(k) > -1; }); }
  function em(k) { return '<em>' + WHAT[k].name + '</em>'; }
  // The biggest set already picked that holds everything in k.
  function heldBy(k) {
    return sent().filter(function (s) { return s !== k && within(k, s); })
      .sort(function (x, y) { return WHAT[y].books.length - WHAT[x].books.length; })[0] || null;
  }
  // Smaller picks that k would charge for a second time.
  function repeats(k) { return sent().filter(function (s) { return s !== k && within(s, k); }); }
  function names(list) {
    var n = list.map(em);
    return n.length > 1 ? n.slice(0, -1).join(', ') + ' and ' + n[n.length - 1] : n[0];
  }
  // Line for the bottom of an offer, when a set in it holds something picked earlier.
  function cartNote(offered) {
    var r = repeats(offered);
    return r.length ? '<p class="evu-note">You picked ' + names(r) + ' earlier. If you choose a set that includes ' + (r.length > 1 ? 'them' : 'it') +
      ', press Remove beside ' + (r.length > 1 ? 'them' : 'it') + ' at checkout so you only pay once.</p>' : '';
  }
  // Remember a link only when it really opens checkout (offers stop the click before it gets here).
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a[href*="gumroad.com/l/"]'), k = a && paidPerm(a.href);
    if (!k || !WHAT[k]) return;
    try { var p = JSON.parse(localStorage.getItem(CART) || '{}'); p[k] = Date.now(); localStorage.setItem(CART, JSON.stringify(p)); } catch (x) {}
  }, true);

  // A set's checkout link, keeping the ad's UTM tags from the link that was clicked.
  function withTags(fromHref, base) {
    var u = new URL(base);
    try { new URL(fromHref).searchParams.forEach(function (v, k) { if (/^utm_/.test(k)) u.searchParams.set(k, v); }); } catch (e) {}
    return u.toString();
  }
  function openCheck(link, k, set, dupes) {
    addCss();
    var one = WHAT[k].books.length === 1, them = dupes.length > 1 ? 'them' : 'it';
    var back = document.createElement('div');
    back.className = 'evu-back';
    back.setAttribute('role', 'dialog');
    back.setAttribute('aria-modal', 'true');
    back.setAttribute('aria-labelledby', 'evu-title');
    back.innerHTML = '<div class="evu"><button type="button" class="evu-x" aria-label="Close">&times;</button>' +
      (set ?
        '<h3 id="evu-title" class="evu-top">' + (one ? 'This book is' : 'These books are') + ' already in your set.</h3>' +
        '<p>You picked ' + em(set) + ' earlier, and ' + (one ? 'this book is' : 'these books are') + ' part of it.</p>' +
        '<a class="evu-yes" href="' + withTags(link.href, WHAT[set].url) + '">Go to my set</a>' +
        '<button type="button" class="evu-no">Buy ' + (one ? 'this book' : 'these') + ' instead</button>' +
        '<p class="evu-note">Switching? Press Remove beside the set at checkout so you only pay once.</p>'
      :
        '<h3 id="evu-title" class="evu-top">This set includes ' + (dupes.length > 1 || WHAT[dupes[0]].books.length > 1 ? 'books' : 'a book') + ' you picked earlier.</h3>' +
        '<p>If ' + names(dupes) + ' ' + (dupes.length > 1 ? 'are' : 'is') + ' still in your cart, press Remove beside ' + them + ' at checkout so you only pay once.</p>' +
        '<button type="button" class="evu-yes evu-go">Continue to checkout</button>') +
      '</div>';
    document.body.appendChild(back);
    requestAnimationFrame(function () { back.classList.add('on'); });
    back.querySelector('.evu-yes').focus();
    function close() { back.remove(); document.removeEventListener('keydown', esc); link.focus(); }
    function esc(e) { if (e.key === 'Escape') close(); }
    document.addEventListener('keydown', esc);
    back.querySelector('.evu-x').onclick = close;
    back.addEventListener('click', function (e) { if (e.target === back) close(); });
    back.querySelector('.evu-no,.evu-go').onclick = function () { close(); passthrough = true; link.click(); passthrough = false; };
  }
  function addCss() {
    if (document.getElementById('evu-css')) return;
    var st = document.createElement('style'); st.id = 'evu-css'; st.textContent = css; document.head.appendChild(st);
  }

  var css =
    '.evu-back{position:fixed;inset:0;background:rgba(30,26,22,.55);display:flex;align-items:center;justify-content:center;z-index:9999;padding:18px;opacity:0;transition:opacity .2s}' +
    '.evu-back.on{opacity:1}' +
    '.evu{position:relative;background:var(--card,#fcf9f2);color:var(--ink,#2b2622);max-width:520px;width:100%;max-height:calc(100vh - 36px);overflow:auto;border-radius:12px;padding:34px 32px 26px;box-shadow:0 30px 70px -20px rgba(0,0,0,.5);text-align:center;transform:translateY(10px);transition:transform .25s}' +
    '.evu-back.on .evu{transform:none}' +
    '.evu:before{content:"";position:absolute;inset:9px;border:1px solid var(--gold-soft,#d8bd85);border-radius:7px;pointer-events:none}' +
    '.evu-x{position:absolute;top:12px;right:14px;background:none;border:0;font-size:26px;line-height:1;color:#8a8076;cursor:pointer;z-index:1}' +
    '.evu-covers{display:flex;justify-content:center;align-items:flex-end;margin:0 0 18px;height:150px}' +
    '.evu-covers img{width:82px;height:123px;max-width:none;object-fit:cover;border-radius:2px 4px 4px 2px;box-shadow:0 10px 18px -8px rgba(0,0,0,.5);margin:0 -10px}' +
    '.evu-covers:not(.evu-six) img:nth-child(1){transform:rotate(-8deg)}' +
    '.evu-covers:not(.evu-six) img:nth-child(2){width:96px;height:144px;z-index:2;position:relative}' +
    '.evu-covers:not(.evu-six) img:nth-child(3){transform:rotate(8deg)}' +
    '.evu-six{height:118px;margin-bottom:16px}' +
    '.evu-six img{width:70px;height:105px;margin:0 -7px}' +
    '.evu-six img:nth-child(odd){transform:translateY(-8px)}' +
    '.evu-k{font:600 11.5px/1 var(--body,Arial);letter-spacing:.2em;text-transform:uppercase;color:var(--claret,#7a2e33);margin:0 0 10px}' +
    '.evu h3{font-family:var(--display,Georgia);font-size:27px;line-height:1.2;margin:0 0 10px;font-weight:600}' +
    '.evu h3 em{color:var(--green,#2f4a3f)}' +
    '.evu p{font:400 16px/1.55 var(--body,Arial);color:var(--ink-soft,#544c45);margin:0 0 20px}' +
    '.evu-price{font-family:var(--display,Georgia);font-size:26px;margin:0 0 18px}' +
    '.evu-price s{font:400 15px var(--body,Arial);color:#9a9086;margin-right:6px}' +
    '.evu-price span{display:inline-block;margin-left:8px;font:700 12px/1 var(--body,Arial);letter-spacing:.08em;background:var(--claret,#7a2e33);color:#fbf0dc;padding:6px 9px;border-radius:20px;vertical-align:middle}' +
    '.evu-opts{display:grid;gap:10px;margin:0 0 12px;text-align:left}' +
    '.evu-opt{position:relative;display:grid;grid-template-columns:1fr auto;align-items:center;gap:4px 14px;padding:15px 16px;border:1.5px solid var(--gold-soft,#d8bd85);border-radius:8px;text-decoration:none;color:var(--ink,#2b2622);background:#fff;transition:border-color .2s,background .2s}' +
    '.evu-opt:hover{border-color:var(--green,#2f4a3f);color:var(--ink,#2b2622)}' +
    '.evu-opt b{font:600 18px/1.25 var(--display,Georgia)}' +
    '.evu-opt i{grid-column:1;font:400 13.5px/1.4 var(--body,Arial);color:var(--ink-soft,#544c45)}' +
    '.evu-opt u{grid-column:2;grid-row:1/span 2;text-decoration:none;text-align:right;font:600 19px/1.2 var(--display,Georgia);white-space:nowrap}' +
    '.evu-opt u s{display:block;font:400 13px var(--body,Arial);color:#9a9086}' +
    '.evu-opt u em{display:block;font:700 11px/1 var(--body,Arial);letter-spacing:.06em;font-style:normal;color:var(--claret,#7a2e33);margin-top:4px}' +
    '.evu-best{background:var(--green,#2f4a3f);border-color:var(--green,#2f4a3f);color:#fff;padding-top:22px}' +
    '.evu-best:hover{background:var(--green-2,#3c5c4f);color:#fff}' +
    '.evu-best i{color:#e3ebe6}.evu-best u s{color:#b9c9c0}.evu-best u em{color:#f1d9a4}' +
    '.evu-tag{position:absolute;top:-9px;left:14px;background:var(--claret,#7a2e33);color:#fbf0dc;font:700 10.5px/1 var(--body,Arial);letter-spacing:.1em;text-transform:uppercase;padding:5px 9px;border-radius:20px}' +
    '.evu-yes{display:block;background:var(--green,#2f4a3f);color:#fff;font:700 16px/1 var(--body,Arial);padding:17px 20px;border-radius:6px;text-decoration:none;margin:0 0 12px;transition:background .2s}' +
    '.evu-yes:hover{background:var(--green-2,#3c5c4f);color:#fff}' +
    '.evu-note{font-size:15px!important;margin:14px 0 0!important;color:var(--ink-soft,#544c45)!important}' +
    '.evu-no{display:block;width:100%;box-sizing:border-box;background:#fff;border:1.5px solid var(--green,#2f4a3f);border-radius:6px;font:700 16px/1.2 var(--body,Arial);color:var(--green,#2f4a3f);cursor:pointer;padding:15px 20px}' +
    '.evu-no:hover{background:#f1f4f0}' +
    'button.evu-yes{width:100%;border:0;cursor:pointer}' +
    '.evu .evu-top{padding:14px 12px 0}' +
    '@media (max-height:600px){.evu{padding-top:24px}.evu-covers{height:110px;margin-bottom:10px}.evu-covers img{width:62px;height:93px}.evu-covers:not(.evu-six) img:nth-child(2){width:72px;height:108px}.evu-six{height:84px}.evu-six img{width:50px;height:75px}.evu p{margin-bottom:12px}}' +
    '@media (max-width:480px){.evu{padding:30px 20px 22px}.evu h3{font-size:23px}.evu-six img{width:54px;height:81px;margin:0 -6px}.evu-opt{padding:14px 13px}.evu-best{padding-top:21px}.evu-opt b{font-size:16.5px}.evu-opt u{font-size:17px}}';

  function openOffer(link, others) {
    markSeen();
    var here = perm(link.href), chosen = others.concat([here]).filter(function (k) { return BOOKS[k]; });
    var singles = chosen.reduce(function (t, k) { return t + BOOKS[k].price; }, 0), bundle = parseFloat(PRICE);
    var kicker = 'Before you go',
        title = ALL ? COPY.titleAll : COPY.title,
        body = ALL ? COPY.bodyAll : COPY.body,
        note = '';
    var big = ALL && TWELVE && document.body.getAttribute('data-offer') === '6-12';
    if (big) {
      title = 'Twelve books for <em>less than the price of six.</em>';
      body = 'Take all twelve books, or the six in ' + ALL.name + '. This book is included either way.';
    }
    if (big && others.length) {
      kicker = 'A better deal';
      body = 'You already picked ' + others.map(function (k) { return '<em>' + BOOKS[k].title + '</em>'; }).join(' and ') + '. Both sets include ' + (others.length > 1 ? 'them' : 'it') + ', and this book too.';
    } else if (others.length) {
      var names = others.map(function (k) { return '<em>' + BOOKS[k].title + '</em>'; }).join(' and ');
      kicker = 'A better deal';
      if (singles >= bundle) {
        title = 'The bundle is <em>' + money(singles - bundle) + ' cheaper</em> than buying these separately.';
        body = 'You already picked ' + names + '. Get all ' + COUNT + ' together for ' + money(bundle) + ' instead.';
      } else {
        title = (COUNT === 'three' ? 'Add the third book' : 'Get the whole set') + ' for <em>just ' + money(bundle - singles) + ' more.</em>';
        body = 'You already picked ' + names + '. For ' + money(bundle) + ' you get all ' + COUNT + ', this one included.';
      }
    }
    note = cartNote(perm(big ? TWELVE.bundle : ALL ? ALL.bundle : BUNDLE));
    addCss();
    var back = document.createElement('div');
    back.className = 'evu-back';
    back.setAttribute('role', 'dialog');
    back.setAttribute('aria-modal', 'true');
    back.setAttribute('aria-labelledby', 'evu-title');
    back.innerHTML =
      '<div class="evu">' +
        '<button type="button" class="evu-x" aria-label="Close">&times;</button>' +
        '<div class="evu-covers' + (ALL || COVERS.length > 3 ? ' evu-six' : '') + '" aria-hidden="true">' +
          (big ? TWELVE.covers : ALL ? ALL.covers : COVERS).map(function (s) { return '<img src="/covers/' + s + '.jpg" alt="">'; }).join('') +
        '</div>' +
        '<p class="evu-k">' + kicker + '</p>' +
        '<h3 id="evu-title">' + title + '</h3>' +
        '<p>' + body + '</p>' +
        (big ?
        '<div class="evu-opts">' +
          '<a class="evu-opt evu-best evu-yes-twelve" href="' + bundleUrl(link.href, TWELVE.bundle, 'upsell-all12') + '"><span class="evu-tag">Best value</span>' +
            '<b>All twelve books</b><i>The six below, plus the six Whitlock Brothers romances</i>' +
            '<u><s>$' + TWELVE.full + '</s>$' + TWELVE.price + '<em>SAVE ' + TWELVE.save + '%</em></u></a>' +
          '<a class="evu-opt evu-yes-all" href="' + bundleUrl(link.href, ALL.bundle, 'upsell-all6') + '">' +
            '<b>Six books</b><i>' + ALL.line + '</i>' +
            '<u><s>$' + ALL.full + '</s>$' + ALL.price + '<em>SAVE ' + ALL.save + '%</em></u></a>' +
        '</div>'
        : ALL ?
        '<div class="evu-opts">' +
          '<a class="evu-opt evu-best evu-yes-all" href="' + bundleUrl(link.href, ALL.bundle, 'upsell-all6') + '"><span class="evu-tag">Best value</span>' +
            '<b>All six books</b><i>' + ALL.line + '</i>' +
            '<u><s>$' + ALL.full + '</s>$' + ALL.price + '<em>SAVE ' + ALL.save + '%</em></u></a>' +
          '<a class="evu-opt evu-yes-set" href="' + bundleUrl(link.href, BUNDLE, 'upsell-set3') + '">' +
            '<b>' + COPY.three + '</b><i>' + NAME + '</i>' +
            '<u><s>$' + FULL + '</s>$' + PRICE + '<em>SAVE ' + SAVE + '%</em></u></a>' +
        '</div>'
        :
        '<div class="evu-price"><s>$' + FULL + '</s>$' + PRICE + '<span>SAVE ' + SAVE + '%</span></div>' +
        '<a class="evu-yes" href="' + bundleUrl(link.href, BUNDLE, 'upsell-set3') + '">Yes, I want all ' + COUNT + '</a>') +
        '<button type="button" class="evu-no">No thanks, just this book</button>' + note +
      '</div>';
    document.body.appendChild(back);
    requestAnimationFrame(function () { back.classList.add('on'); });
    back.querySelector('.evu-opt,.evu-yes').focus();

    function close() { back.remove(); document.removeEventListener('keydown', esc); link.focus(); }
    function esc(e) { if (e.key === 'Escape') close(); }
    document.addEventListener('keydown', esc);
    back.querySelector('.evu-x').onclick = close;
    back.addEventListener('click', function (e) { if (e.target === back) close(); });
    Array.prototype.forEach.call(back.querySelectorAll('.evu-opt,.evu-yes'), function (y) { y.addEventListener('click', forget); });
    back.querySelector('.evu-no').onclick = function () {
      close();
      if (others.length) markOffered(here);
      passthrough = true;
      link.click();          // goes to the single-book checkout and fires the normal tracking
      passthrough = false;
    };
  }


  // Someone buying a three-book set is offered one step up: all six books.
  function upSeen() { try { return sessionStorage.getItem('ev_all_offer_seen') === '1'; } catch (e) { return false; } }
  function openUpgrade(link, set) {
    try { sessionStorage.setItem('ev_all_offer_seen', '1'); } catch (e) {}
    addCss();
    var extra = money(parseFloat(ALL.price) - parseFloat(set.price)).replace(/\.00$/, '');
    var back = document.createElement('div');
    back.className = 'evu-back';
    back.setAttribute('role', 'dialog');
    back.setAttribute('aria-modal', 'true');
    back.setAttribute('aria-labelledby', 'evu-title');
    back.innerHTML =
      '<div class="evu">' +
        '<button type="button" class="evu-x" aria-label="Close">&times;</button>' +
        '<div class="evu-covers evu-six" aria-hidden="true">' +
          ALL.covers.map(function (c) { return '<img src="/covers/' + c + '.jpg" alt="">'; }).join('') +
        '</div>' +
        '<p class="evu-k">Before you go</p>' +
        '<h3 id="evu-title">Get all six books for <em>just ' + extra + ' more.</em></h3>' +
        '<p>Six Emma Velott romances in one set, the three in ' + set.name + ' included.</p>' +
        '<div class="evu-price"><s>$' + ALL.full + '</s>$' + ALL.price + '<span>SAVE ' + ALL.save + '%</span></div>' +
        '<a class="evu-yes" href="' + bundleUrl(link.href, ALL.bundle, 'upsell-3to6') + '">Yes, I want all six</a>' +
        '<button type="button" class="evu-no">No thanks, just these three</button>' + cartNote(perm(ALL.bundle)) +
      '</div>';
    document.body.appendChild(back);
    requestAnimationFrame(function () { back.classList.add('on'); });
    back.querySelector('.evu-yes').focus();
    function close() { back.remove(); document.removeEventListener('keydown', esc); link.focus(); }
    function esc(e) { if (e.key === 'Escape') close(); }
    document.addEventListener('keydown', esc);
    back.querySelector('.evu-x').onclick = close;
    back.addEventListener('click', function (e) { if (e.target === back) close(); });
    back.querySelector('.evu-no').onclick = function () {
      close();
      passthrough = true;
      link.click();          // goes to the three-book checkout and fires the normal tracking
      passthrough = false;
    };
  }

  // Someone buying a six-book set is offered both sets together: all twelve books.
  function twSeen() { try { return sessionStorage.getItem('ev_twelve_offer_seen') === '1'; } catch (e) { return false; } }
  function openTwelve(link) {
    try { sessionStorage.setItem('ev_twelve_offer_seen', '1'); } catch (e) {}
    addCss();
    var extra = money(parseFloat(TWELVE.price) - parseFloat(TWELVE.six)).replace(/\.00$/, '');
    var back = document.createElement('div');
    back.className = 'evu-back';
    back.setAttribute('role', 'dialog');
    back.setAttribute('aria-modal', 'true');
    back.setAttribute('aria-labelledby', 'evu-title');
    back.innerHTML =
      '<div class="evu">' +
        '<button type="button" class="evu-x" aria-label="Close">&times;</button>' +
        '<div class="evu-covers evu-six" aria-hidden="true">' +
          TWELVE.covers.map(function (c) { return '<img src="/covers/' + c + '.jpg" alt="">'; }).join('') +
        '</div>' +
        '<p class="evu-k">Do you also want to add this?</p>' +
        '<h3 id="evu-title">Add six more books for <em>just ' + extra + ' more.</em></h3>' +
        '<p>Get both six-book sets together. Twelve clean Regency romances, the six you picked included.</p>' +
        '<div class="evu-price"><s>$' + TWELVE.full + '</s>$' + TWELVE.price + '<span>SAVE ' + TWELVE.save + '%</span></div>' +
        '<a class="evu-yes" href="' + bundleUrl(link.href, TWELVE.bundle, 'upsell-6to12') + '">Yes, I want all twelve</a>' +
        '<button type="button" class="evu-no">No thanks, just these six</button>' + cartNote(perm(TWELVE.bundle)) +
      '</div>';
    document.body.appendChild(back);
    requestAnimationFrame(function () { back.classList.add('on'); });
    back.querySelector('.evu-yes').focus();
    function close() { back.remove(); document.removeEventListener('keydown', esc); link.focus(); }
    function esc(e) { if (e.key === 'Escape') close(); }
    document.addEventListener('keydown', esc);
    back.querySelector('.evu-x').onclick = close;
    back.addEventListener('click', function (e) { if (e.target === back) close(); });
    back.querySelector('.evu-no').onclick = function () {
      close();
      passthrough = true;
      link.click();          // goes to the six-book checkout and fires the normal tracking
      passthrough = false;
    };
  }

  // Runs on window, before the site's own click tracking on document,
  // so a checkout is only recorded once the reader has actually chosen.
  // Books the reader already said "just this book" to on this visit, so we don't ask twice.
  function wasOffered(k) { try { return (sessionStorage.getItem('ev_reoffered') || '').split(',').indexOf(k) > -1; } catch (e) { return false; } }
  function markOffered(k) { try { var v = sessionStorage.getItem('ev_reoffered'); sessionStorage.setItem('ev_reoffered', (v ? v + ',' : '') + k); } catch (e) {} }
  window.addEventListener('click', function (e) {
    if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    var a = e.target.closest && e.target.closest('a[href*="gumroad.com/l/"]');
    if (!a || a.closest('.evu')) return;
    var here = perm(a.href), set = null, i, pay = paidPerm(a.href), held;
    if (pay && WHAT[pay] && !passthrough && !e.defaultPrevented && (held = heldBy(pay))) {
      e.preventDefault(); e.stopPropagation(); openCheck(a, pay, held, []); return;
    }
    // Opens the reminder when this set would go to checkout with no offer in front of it.
    function remind() {
      var d = pay && WHAT[pay] && !passthrough && !e.defaultPrevented ? repeats(pay) : [];
      if (d.length) { e.preventDefault(); e.stopPropagation(); openCheck(a, pay, null, d); }
    }
    // A page marked data-quick (the Christmas ad landing page) goes straight to payment, with no twelve-book offer.
    if (TWELVE && !document.body.hasAttribute('data-quick') && !passthrough && !e.defaultPrevented && !twSeen() && TWELVE.sets.some(function (b) { return a.href.indexOf(b) === 0; })) {
      e.preventDefault(); e.stopPropagation(); openTwelve(a); return;
    }
    if (ALL0 && a.href.indexOf(ALL0.bundle) === 0) { for (i = 0; i < SETS.length; i++) { use(SETS[i]); forget(); } remind(); return; }
    for (i = 0; i < SETS.length; i++) {
      if (a.href.indexOf(SETS[i].bundle) === 0) {
        use(SETS[i]); forget();
        if (ALL && !passthrough && !e.defaultPrevented && !upSeen()) { e.preventDefault(); e.stopPropagation(); openUpgrade(a, SETS[i]); }
        else remind();
        return;
      }
    }
    for (i = 0; i < SETS.length; i++) { if (here && SETS[i].books[here]) set = SETS[i]; }
    if (!set) { remind(); return; }   // not one of our single books: no offer
    use(set);
    if (passthrough || e.defaultPrevented) { if (here) remember(here); return; }
    var others = Object.keys(picks()).filter(function (k) { return k !== here; });
    var show = others.length ? !wasOffered(here) : !seen();
    if (!show) { if (here) remember(here); return; }
    e.preventDefault();
    e.stopPropagation();
    openOffer(a, others);
  }, true);
})();
