#!/usr/bin/env python3
"""Build the VitalRank site: applies Decap CMS content to the static HTML
templates (marker regions), then renders the blog.

Usage:  python3 build.py
Content model:
  content/pages/*.yml        one file per main page (home, about, services, contact, blog)
  content/services/*.md      one file per service (YAML frontmatter fields + markdown body)
  content/settings/site.yml  shared header / CTA / footer content
  content/testimonials.yml   shared testimonials
  content/blog/*.md          blog posts

Marker syntax inside the HTML templates (markers are preserved in the output,
so builds are idempotent):
  <!-- cms:s:key -->...<!-- /cms -->    short string (HTML-escaped)
  <!-- cms:a:key:attr -->...whole element...<!-- /cms -->  one attribute (attr="value")
  of the wrapped element is rewritten from the CMS value; the comments must
  stay OUTSIDE the tag or browsers leak the markup as visible text;
                                        the marker sits OUTSIDE the attribute so
                                        placeholders etc. render clean text
  <!-- cms:t:key -->...<!-- /cms -->    long text (HTML-escaped)
  <!-- cms:m:key -->...<!-- /cms -->    markdown block -> HTML
  <!-- cms:m:key:dots -->...<!-- /cms -->  markdown, <ul> gets class="dots"
  <!-- cms:img:key -->...<img ...>...<!-- /cms -->  image (fields: key, key_alt)
  <!-- cms:list:key -->
  <template>...{{field}} / {{{raw_html}}}...</template>
  <!-- /cms -->                         repeated block: the <template> is kept
                                        verbatim and items are re-rendered after it.
                                        Templates MUST use data-href/data-src for
                                        link/image placeholders (Dec 7, 2026):
                                        crawlers read a raw href/src inside a
                                        <template> as a real link and 404 on
                                        /{{url}} etc. render_items() turns the
                                        data-* attributes back into href/src
                                        on the rendered items only.
  <!-- cms:posts:recent -->
  <template>...</template>
  <!-- /cms -->                         latest 3 blog posts, same mechanism

Key prefixes:  site.*       -> content/settings/site.yml
               testimonials -> content/testimonials.yml
               anything else -> the page's own content file
               (service markdown body is addressable as key "body")
"""
import re, glob, os, sys, html as htmlmod, json
from datetime import datetime, date, timezone, timedelta

# Site timezone for schema.org datetimes: America/New_York (EST, UTC-5 in Dec).
# Rich Results Test flags date-only values as "invalid datetime / missing
# timezone" (Dec 7, 2026 audit), so dates are emitted as full ISO datetimes.
TZ_SITE = timezone(timedelta(hours=-5))
def _iso_date_str(s):
    """'2026-12-01' -> '2026-12-01T00:00:00-05:00' (already-full values pass through)."""
    s = str(s)
    return s if 'T' in s else s + 'T00:00:00-05:00'
def _iso_mtime(path):
    return datetime.fromtimestamp(os.path.getmtime(path), tz=TZ_SITE).isoformat()

# Default share image for pages with no hero image of their own (tools hub,
# tool pages, legal pages). Reuses the existing homepage hero image.
DEFAULT_OG_IMAGE = '/assets/img/home-hero-blur.webp'

try:
    import yaml
except ImportError:
    yaml = None

ROOT = os.path.dirname(os.path.abspath(__file__))

CHROME_HEADER = """
<header class="site-header">
  <div class="header-bar">
    <a class="logo" href="/" aria-label="VitalRank — home"><!-- cms:img:site.logo --><img src="/assets/logo.svg" alt="VitalRank" width="740" height="99"><!-- /cms --></a>
    <nav class="main-nav" aria-label="Main navigation">
      <a href="/"><!-- cms:s:site.nav_home -->Home<!-- /cms --></a>
      <a href="/about-us/"><!-- cms:s:site.nav_about -->About<!-- /cms --></a>
      <span class="nav-drop"><a href="/services/"><!-- cms:s:site.nav_services -->Services<!-- /cms --></a><span class="nav-sub"><a href="/services/seo-consulting-services/">SEO Consulting Services</a><a href="/services/technical-seo-services/">Technical SEO Services</a><a href="/services/geo-aeo-services/">GEO &amp; AEO Services</a><a href="/services/seo-audit-services/">SEO Audit Services</a><a href="/services/local-seo-services/">Local SEO Services</a><a href="/services/ecommerce-seo-services/">Ecommerce SEO Services</a><a href="/services/b2b-seo-services/">B2B SEO Services</a><a href="/services/enterprise-seo-services-for-large-sites/">Enterprise SEO Services</a></span></span>
      <a href="/tools/"><!-- cms:s:site.nav_tools -->Tools<!-- /cms --></a>
      <a href="/blog/"><!-- cms:s:site.nav_blog -->Blog<!-- /cms --></a>
      <a href="/contact/" class="nav-contact-link"><!-- cms:s:site.nav_contact -->Contact<!-- /cms --></a>
    </nav>
    <a class="btn btn-outline-d" href="/contact/"><!-- cms:s:site.nav_contact -->Contact<!-- /cms --></a>
    <button class="nav-toggle" aria-label="Toggle menu"><span></span><span></span><span></span></button>
  </div>
</header>
"""

CHROME_CTA_FOOTER = """
<div class="band" style="padding-bottom:24px">
  <section class="cta-band">
    <h2 class="reveal"><!-- cms:s:site.cta_title -->Ready to transform your business?<!-- /cms --></h2>
    <a class="btn btn-outline-w reveal" href="/contact/"><!-- cms:s:site.cta_button -->Get started<!-- /cms --></a>
    <hr class="cta-divider">
    <footer class="site-footer">
      <div class="footer-grid">
        <div class="footer-brand">
          <!-- cms:img:site.logo_white --><img src="/assets/logo-white.svg" alt="VitalRank" width="740" height="99"><!-- /cms -->
          <p><!-- cms:t:site.footer_text -->An AI-powered SEO agency for AI-driven SEO &amp; digital services<!-- /cms --></p>
          <div class="social">
<!-- cms:list:site.social -->
<template>
<a data-href="{{url}}" aria-label="{{label}}">{{{icon}}}</a>
</template>
<!-- /cms -->
</div>
        </div>
        <div class="footer-col">
<h3><!-- cms:s:site.footer_col2_title -->Explore<!-- /cms --></h3>
<!-- cms:list:site.footer_col2 -->
<template>
<a data-href="{{url}}">{{label}}</a>
</template>
<!-- /cms -->
</div>
        <div class="footer-col">
<h3><!-- cms:s:site.footer_col3_title -->Services<!-- /cms --></h3>
<!-- cms:list:site.footer_col3 -->
<template>
<a data-href="{{url}}">{{label}}</a>
</template>
<!-- /cms -->
</div>
      </div>
      <div class="footer-bottom">
        <p><!-- cms:s:site.footer_copyright -->© 2027 Vital Rank Digital. All rights reserved.<!-- /cms --></p>
        <div class="footer-legal"><a href="/contact/">Contact</a><a href="/privacy-policy/">Privacy Policy</a><a href="/terms-of-service/">Terms of Service</a><a href="/cookie-policy/">Cookie Policy</a></div>
        <div class="footer-contact">
<!-- cms:list:site.contact_info -->
<template>
<span class="fc-item"><span class="fc-label">{{label}}:</span> <a data-href="{{href}}">{{text}}</a></span>
</template>
<!-- /cms -->
        </div>
      </div>
    </footer>
  </section>
</div>
"""


def render_chrome(kind, sdata, posts):
    tpl = CHROME_HEADER if kind == "header" else CHROME_CTA_FOOTER
    return apply_markers(tpl, {}, sdata, posts)


def inject_chrome(html, sdata, posts):
    header_html = render_chrome("header", sdata, posts)
    footer_html = render_chrome("cta_footer", sdata, posts)
    if "<!-- chrome:header -->" in html:
        html = html.replace("<!-- chrome:header -->", header_html)
    elif '<header class="site-header">' in html:
        # chrome was injected by an earlier build: re-render in place so
        # template changes propagate on rebuild (markers stay idempotent).
        # Surrounding blank lines are swallowed so rebuilds don't
        # accumulate whitespace.
        html = re.sub(r'\n*<header class="site-header">.*?</header>\n*',
                      lambda m: '\n' + header_html.strip('\n') + '\n',
                      html, count=1, flags=re.S)
    if "<!-- chrome:cta_footer -->" in html:
        html = html.replace("<!-- chrome:cta_footer -->", footer_html)
    else:
        # re-render previously injected footer: find the footer band
        # just before the script tag and swap in the fresh template
        script_tag = '<script src="/script.js"></script>'
        si = html.find(script_tag)
        if si != -1:
            band_start = html.rfind('<div class="band" style="padding-bottom:24px">', 0, si)
            if band_start != -1 and 'site-footer' in html[band_start:si]:
                # swallow preceding blank lines so rebuilds stay byte-stable
                bs = band_start
                while bs > 0 and html[bs - 1] == '\n':
                    bs -= 1
                html = html[:bs] + '\n' + footer_html.strip('\n') + '\n' + html[si:]
    # <main> landmark (Dec 7, 2026 PSI audit: it was missing site-wide).
    # Wrap the page content between the header and the CTA/footer band.
    # Idempotent: skipped when a <main> is already present.
    if '<main' not in html:
        hi = html.find('</header>')
        bi = html.find('<div class="band" style="padding-bottom:24px">')
        if hi != -1 and bi != -1 and bi > hi:
            html = html[:hi + len('</header>')] + '\n<main>' + html[hi + len('</header>'):bi] + '</main>\n' + html[bi:]
    return html


# ----------------------------------------------------------------------------
# Template chunks (extracted verbatim from the original hand-built pages)
# ----------------------------------------------------------------------------
PRE_TITLE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
"""
MID_TEMPLATE = """
{META_DESC_TAG}
<link rel="icon" type="image/svg+xml" href="/favicon.svg">
<link rel="icon" type="image/png" sizes="32x32" href="/favicon-32.png">
<link rel="icon" type="image/png" sizes="48x48" href="/favicon-48.png">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="preload" href="/assets/fonts/figtree-500.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/assets/fonts/figtree-700.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/style.css">
</head>
<body>

<!-- chrome:header -->

<section class="post-hero-top">
  <div class="container">
    <div class="post-hero-head">
      {DATE_PILL}
      {H1_TAG}
    </div>
    {HERO_IMG_TAG}
  </div>
</section>

<section class="section">
  <div class="container">
    """
POST_ARTICLE = """
  </div>
</section>

<!-- chrome:cta_footer -->

<script src="/script.js"></script>
</body>
</html>
"""
INDEX_PRE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Blog | VitalRank | AI-Driven SEO &amp; Digital Services</title>
<meta name="description" content="Explore insights from the VitalRank team — SEO best practices, strategy, and digital growth topics.">
<link rel="icon" type="image/svg+xml" href="/favicon.svg">
<link rel="icon" type="image/png" sizes="32x32" href="/favicon-32.png">
<link rel="icon" type="image/png" sizes="48x48" href="/favicon-48.png">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="preload" href="/assets/fonts/figtree-500.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/assets/fonts/figtree-700.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/style.css">
</head>
<body>

<!-- chrome:header -->

<section class="section blog-sec" style="padding-top:150px">
  <div class="container center">
    <div class="label center reveal"><!-- cms:s:blog_label -->Blog posts<!-- /cms --></div>
    <h1 class="section-title reveal"><!-- cms:s:blog_title -->Our blog<!-- /cms --></h1>
    <h2 class="reveal" style="font-size:clamp(22px,2.6vw,30px);font-weight:600;margin-bottom:14px"><!-- cms:h:blog_subtitle -->Explore insights<br>and stay ahead<!-- /cms --></h2>
    <p class="lead reveal"><!-- cms:mi:blog_lead -->Practical SEO and AI search insights from Vishesh Talwar, founder of VitalRank, sharing what works in Google and AI answers right now.<!-- /cms --></p>
    <div class="blog-list" style="text-align:left">
"""
INDEX_POST = """</div>
  </div>
</section>

<!-- chrome:cta_footer -->

<script src="/script.js"></script>
</body>
</html>
"""
# ----------------------------------------------------------------------------
# Minimal Markdown -> HTML (headings, paragraphs, bold, italic, links,
# lists, blockquotes, inline code, hr). Dependency-free on purpose.
# ----------------------------------------------------------------------------
def inline_md(text):
    text = htmlmod.escape(text, quote=False)
    text = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', text)
    text = re.sub(r'(?<!\*)\*([^\*\n]+)\*(?!\*)', r'<em>\1</em>', text)
    text = re.sub(r'`([^`\n]+)`', r'<code>\1</code>', text)
    text = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'<a href="\2">\1</a>', text)
    return text

def plain_md(text):
    """Inline markdown -> plain words (for FAQPage schema, so the schema
    text matches the visible FAQ wording exactly, link markup aside)."""
    text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', str(text))
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
    text = re.sub(r'(?<!\*)\*([^\*\n]+)\*(?!\*)', r'\1', text)
    text = re.sub(r'`([^`\n]+)`', r'\1', text)
    return text

def md_to_html(md, ul_class=None):
    blocks, para, lst = [], [], None
    ul_attr = ' class="%s"' % ul_class if ul_class else ''
    def flush_para():
        if para:
            blocks.append('<p>' + ' '.join(para) + '</p>')
            para.clear()
    def flush_list():
        nonlocal lst
        if lst:
            tag = 'ol' if lst[0] == 'ol' else 'ul'
            attr = ul_attr if tag == 'ul' else ''
            blocks.append('<%s%s>' % (tag, attr) + ''.join('<li>%s</li>' % i for _, i in lst[1:]) + '</%s>' % tag)
            lst = None
    for raw in md.split('\n'):
        line = raw.strip()
        if not line:
            flush_para(); flush_list(); continue
        m = re.match(r'^(#{1,3})\s+(.*)$', line)
        if m:
            flush_para(); flush_list()
            blocks.append('<h%d>%s</h%d>' % (len(m.group(1)), inline_md(m.group(2)), len(m.group(1))))
            continue
        if re.match(r'^---+$', line):
            flush_para(); flush_list(); blocks.append('<hr>'); continue
        if line.startswith('> '):
            flush_para(); flush_list()
            blocks.append('<blockquote><p>%s</p></blockquote>' % inline_md(line[2:].strip()))
            continue
        m = re.match(r'^([-*])\s+(.*)$', line)
        if m:
            flush_para()
            if not lst or lst[0] != 'ul': flush_list(); lst = ['ul']
            lst.append(('ul', inline_md(m.group(2)))); continue
        m = re.match(r'^(\d+)\.\s+(.*)$', line)
        if m:
            flush_para()
            if not lst or lst[0] != 'ol': flush_list(); lst = ['ol']
            lst.append(('ol', inline_md(m.group(2)))); continue
        if lst: flush_list()
        para.append(inline_md(line))
    flush_para(); flush_list()
    return '\n'.join(blocks)

# ----------------------------------------------------------------------------
# CMS marker engine
# ----------------------------------------------------------------------------
CMS_RE = re.compile(
    r'<!--\s*cms:(s|t|m|mi|h|img|list|posts|a):([A-Za-z0-9_.:]+?)\s*-->(.*?)<!--\s*/cms\s*-->',
    re.S)
TPL_RE = re.compile(r'<template>(.*?)</template>', re.S)


def load_yaml_file(path):
    if not yaml or not os.path.exists(path):
        return {}
    try:
        return yaml.safe_load(open(path, encoding='utf-8').read()) or {}
    except Exception as e:
        print('YAML parse failed for %s: %s' % (path, e))
        return {}


def load_service_md(path):
    """Return (frontmatter dict, body markdown) for a service file."""
    txt = open(path, encoding='utf-8').read()
    m = re.match(r'^---\s*\n(.*?)\n---\s*\n(.*)$', txt, re.S)
    if not m:
        return {}, txt
    fm = yaml.safe_load(m.group(1)) if yaml else {}
    return (fm or {}), m.group(2)


def site_data():
    return load_yaml_file(os.path.join(ROOT, 'content', 'settings', 'site.yml'))


def testimonials_data():
    d = load_yaml_file(os.path.join(ROOT, 'content', 'testimonials.yml'))
    if isinstance(d, dict):
        return d.get('testimonials') or []
    return []


def cms_get(key, page_data, sdata):
    if key.startswith('site.'):
        return sdata.get(key[5:])
    if key == 'testimonials':
        return testimonials_data()
    if key in page_data:
        return page_data[key]
    if key == 'body' and '__body__' in page_data:
        return page_data['__body__']
    return None


def render_items(template, items):
    out = []
    for it in items:
        if not isinstance(it, dict):
            it = {'text': it}
        t = template
        t = re.sub(r'\{\{\{(\w+)\}\}\}',
                   lambda m: str(it.get(m.group(1), '')), t)
        t = re.sub(r'="\{\{(\w+)\}\}"',
                   lambda m: '="' + htmlmod.escape(str(it.get(m.group(1), '')), quote=True) + '"', t)
        t = re.sub(r"='\{\{(\w+)\}\}'",
                   lambda m: "='" + htmlmod.escape(str(it.get(m.group(1), '')), quote=True) + "'", t)
        t = re.sub(r'\{\{(\w+)\}\}',
                   lambda m: htmlmod.escape(str(it.get(m.group(1), '')), quote=False), t)
        # templates use data-href/data-src (see header comment): crawlers
        # treat a raw href/src inside <template> as a real link and 404 on
        # /{{url}} etc. Rendered items get the real attributes back here.
        t = t.replace('data-href="', 'href="').replace('data-src="', 'src="')
        # a link left with no URL becomes plain text (avoids dead href="")
        t = re.sub(r'<a href="">(.*?)</a>', r'<span>\1</span>', t)
        out.append(t.strip())
    return '\n'.join(out)


def set_img_attrs(tag, src, alt):
    tag = re.sub(r'src="[^"]*"',
                 'src="%s"' % htmlmod.escape(src, quote=True), tag, count=1)
    if alt is None:
        return tag
    alt_esc = htmlmod.escape(str(alt), quote=True)
    if re.search(r'\balt="', tag):
        tag = re.sub(r'alt="[^"]*"', 'alt="%s"' % alt_esc, tag, count=1)
    else:
        tag = tag.replace('<img', '<img alt="%s"' % alt_esc, 1)
    return tag


def apply_markers(html, page_data, sdata, posts):
    """Replace all cms marker regions with content values. Markers are kept
    in the output so the build stays idempotent."""
    def rep(m):
        kind, keyspec, inner = m.group(1), m.group(2), m.group(3)
        if ':' in keyspec:
            key, _, opt = keyspec.partition(':')
        else:
            key, opt = keyspec, ''
        open_c = '<!-- cms:%s:%s -->' % (kind, keyspec)
        close_c = '<!-- /cms -->'

        def list_render(items):
            tm = TPL_RE.search(inner)
            if not tm:
                return None
            template = tm.group(1)
            head = inner[:tm.end()]
            if not isinstance(items, list) or not items:
                return open_c + head + close_c
            return open_c + head + render_items(template, items) + close_c

        if kind == 'posts':
            items = []
            for fm in (posts or [])[:3]:
                items.append({
                    'url': '/blog/%s/' % fm['slug'],
                    'image': fm.get('image', ''),
                    'image_alt': fm.get('image_alt', fm.get('title', '')),
                    'date': display_date(fm['date_obj']),
                    'title': fm.get('title', ''),
                })
            rendered = list_render(items)
            return rendered if rendered is not None else m.group(0)

        val = cms_get(key, page_data, sdata)

        if kind == 'list':
            rendered = list_render(val)
            return rendered if rendered is not None else m.group(0)

        if kind == 'a':
            # element-attribute marker: the comments wrap the WHOLE element,
            # e.g. <!-- cms:a:form_name_ph:placeholder --><input ... placeholder="Your name" ...><!-- /cms -->
            # Comments must never sit inside a tag: browsers end the tag at
            # the first ">" inside the comment and leak the rest as visible
            # text. Here we rewrite the named attribute's value in place.
            if val is None:
                return m.group(0)
            new_inner = re.sub(
                r'(%s\s*=\s*")([^"]*)(")' % re.escape(opt),
                lambda am: am.group(1) + htmlmod.escape(str(val).strip(), quote=True) + am.group(3),
                inner, count=1)
            return open_c + new_inner + close_c

        if val is None:
            return m.group(0)
        if kind in ('s', 't'):
            new_inner = htmlmod.escape(str(val).strip(), quote=False)
        elif kind == 'mi':
            new_inner = inline_md(str(val).strip())
        elif kind == 'h':
            new_inner = str(val).strip()
        elif kind == 'm':
            new_inner = md_to_html(str(val),
                                   ul_class=opt if opt else None)
        elif kind == 'img':
            src = str(val).strip()
            alt = cms_get(key + '_alt', page_data, sdata)
            new_inner = re.sub(r'<img\b[^>]*>',
                               lambda im: set_img_attrs(im.group(0), src, alt),
                               inner, count=1)
            mobile_src = cms_get(key + '_mobile', page_data, sdata)
            if mobile_src and '<source' in new_inner:
                ms = htmlmod.escape(str(mobile_src).strip(), quote=True)
                new_inner = re.sub(r'(<source\b[^>]*?\bsrcset=")[^"]*(")',
                                   r'\g<1>' + ms + r'\g<2>',
                                   new_inner, count=1)
            if new_inner == inner and src:
                # no <img> found in region; nothing to do
                return m.group(0)
        else:
            return m.group(0)
        return open_c + new_inner + close_c

    return CMS_RE.sub(rep, html)


def apply_head_tags(html, path, data, og_image=None, og_type='website'):
    """Insert canonical + complete Open Graph / Twitter share tags.

    Any existing canonical/og:/twitter: tags are stripped first, so the
    block is complete and idempotent across rebuilds.
    """
    data = data or {}
    html = re.sub(r'<link rel="canonical"[^>]*>\n?', '', html)
    html = re.sub(r'<meta name="robots"[^>]*>\n?', '', html)
    html = re.sub(r'<meta property="og:[^>]*>\n?', '', html)
    html = re.sub(r'<meta name="twitter:[^>]*>\n?', '', html)
    title = data.get('og_title') or data.get('seo_title') or data.get('title') or 'VitalRank'
    desc = (data.get('og_description') or data.get('meta_description')
            or data.get('description') or '')
    # Pages with no hero image of their own (tools hub, tool pages, legal
    # pages) used to ship with no og:image at all (Dec 7, 2026 audit B).
    # Fall back to the existing homepage hero image — no new artwork.
    if not og_image:
        og_image = DEFAULT_OG_IMAGE
    lines = ['<meta name="robots" content="index, follow">',
             '<link rel="canonical" href="%s%s">' % (SITE_URL, path),
             '<meta property="og:title" content="%s">'
             % htmlmod.escape(str(title), quote=True)]
    if desc:
        lines.append('<meta property="og:description" content="%s">'
                     % htmlmod.escape(str(desc), quote=True))
    lines.append('<meta property="og:type" content="%s">' % og_type)
    lines.append('<meta property="og:url" content="%s%s">' % (SITE_URL, path))
    if og_image:
        img_abs = og_image if og_image.startswith('http') else SITE_URL + og_image
        lines.append('<meta property="og:image" content="%s">'
                     % htmlmod.escape(img_abs, quote=True))
        if og_image.endswith('og-card.jpg'):
            lines.append('<meta property="og:image:width" content="1200">')
            lines.append('<meta property="og:image:height" content="630">')
            lines.append('<meta property="og:image:type" content="image/jpeg">')
    lines.append('<meta name="twitter:card" content="summary_large_image">')
    lines.append('<meta name="twitter:title" content="%s">'
                 % htmlmod.escape(str(title), quote=True))
    if desc:
        lines.append('<meta name="twitter:description" content="%s">'
                     % htmlmod.escape(str(desc), quote=True))
    if og_image:
        lines.append('<meta name="twitter:image" content="%s">'
                     % htmlmod.escape(img_abs, quote=True))
    block = '\n'.join(lines) + '\n'
    return html.replace('</head>', block + '</head>', 1)


def apply_meta(html, data):
    """Apply SEO title / meta description / OG tags from a content dict."""
    if not data:
        return html
    if data.get('seo_title'):
        html = re.sub(r'<title>.*?</title>',
                      '<title>' + htmlmod.escape(str(data['seo_title'])) + '</title>',
                      html, count=1, flags=re.S)
    if data.get('meta_description'):
        desc_esc = htmlmod.escape(str(data['meta_description']), quote=True)
        html = re.sub(r'<meta name="description" content=".*?">',
                      '<meta name="description" content="%s">' % desc_esc,
                      html, count=1)
    if data.get('og_title'):
        ogt_esc = htmlmod.escape(str(data['og_title']), quote=True)
        if 'property="og:title"' in html:
            html = re.sub(r'<meta property="og:title" content=".*?">',
                          '<meta property="og:title" content="%s">' % ogt_esc,
                          html, count=1)
    if data.get('og_description'):
        ogd_esc = htmlmod.escape(str(data['og_description']), quote=True)
        if 'property="og:description"' in html:
            html = re.sub(r'<meta property="og:description" content=".*?">',
                          '<meta property="og:description" content="%s">' % ogd_esc,
                          html, count=1)
    return html


# ----------------------------------------------------------------------------
# Structured data (JSON-LD schema) — generated from CMS content on every build,
# so edits to titles, descriptions, services, posts, contact info, or social
# links flow into the schema automatically. Replaces any existing block so
# rebuilds never duplicate it.
# ----------------------------------------------------------------------------

# Placeholder social URLs from the template — never ship these as sameAs.
_SOCIAL_PLACEHOLDERS = (
    'facebook.com/facebook', 'instagram.com/instagram',
    'youtube.com/youtube',
)

def _abs_url(path):
    if not path:
        return None
    return path if path.startswith('http') else SITE_URL + path

def _org_node(sdata):
    org_id = SITE_URL + '/#organization'
    org = {
        '@type': 'Organization',
        '@id': org_id,
        'name': sdata.get('site_name') or 'VitalRank',
        'url': SITE_URL + '/',
    }
    if sdata.get('tagline'):
        org['description'] = sdata['tagline']
    logo = _abs_url(sdata.get('logo'))
    if logo:
        org['logo'] = logo
    same_as = [s.get('url') for s in (sdata.get('social') or [])
               if s.get('url') and not any(p in s['url'] for p in _SOCIAL_PLACEHOLDERS)
               and s['url'].rstrip('/') not in ('https://twitter.com', 'http://twitter.com')]
    if same_as:
        org['sameAs'] = same_as
    contact = {}
    for item in (sdata.get('contact_info') or []):
        label = str(item.get('label', '')).lower()
        href = str(item.get('href', '') or '')
        text = str(item.get('text', '') or '')
        if 'mail' in label and href.startswith('mailto:'):
            contact['email'] = href[len('mailto:'):]
        elif 'phone' in label or 'tel' in label:
            contact['telephone'] = text or href.replace('tel:', '')
    if contact:
        contact['@type'] = 'ContactPoint'
        contact['contactType'] = 'customer service'
        org['contactPoint'] = contact
    # areaServed on the Organization node (Dec 8, 2026, Vishesh: area served
    # everywhere on the site + add New York). The Organization node is shared
    # by every page, so this puts the service area in the schema site-wide,
    # homepage included. Single source of truth: the Local SEO service
    # page's area_served frontmatter — edit the list there and every page's
    # Organization schema updates on the next build. No street address or
    # phone here: NAP waits for the Google Business Profile setup, so the
    # schema never carries an invented address.
    try:
        fm, _ = load_service_md(os.path.join(
            ROOT, 'content', 'services', 'local-seo-services.md'))
        areas = []
        for a in (fm.get('area_served') or []):
            if isinstance(a, dict):
                a = a.get('text') or a.get('name')
            if a:
                areas.append(str(a))
        if areas:
            org['areaServed'] = [
                {'@type': 'City' if ',' in n else 'State', 'name': n}
                for n in areas]
    except Exception:
        pass
    return org

def _service_list():
    """All services with built pages: (slug, title, description, image)."""
    out = []
    for md_path in sorted(glob.glob(os.path.join(ROOT, 'content', 'services', '*.md'))):
        slug = os.path.splitext(os.path.basename(md_path))[0]
        if not os.path.exists(os.path.join(ROOT, 'services', slug, 'index.html')):
            continue
        fm, _ = load_service_md(md_path)
        out.append((slug, fm.get('title', slug),
                    fm.get('meta_description', ''), fm.get('image')))
    return out

def parse_faqs_field(value):
    """Parse a blog post's `faqs` frontmatter field, format
    `Question? || Answer. ;; Question? || Answer.` (one line), into a list
    of {'q': ..., 'a': ...} dicts — the same shape tool/service pages use,
    so the visible FAQ section and the FAQPage schema always match."""
    faqs = []
    if not value:
        return faqs
    for item in str(value).split(';;'):
        if '||' not in item:
            continue
        q, a = item.split('||', 1)
        q, a = q.strip(), a.strip()
        if q and a:
            faqs.append({'q': q, 'a': a})
    return faqs


def build_jsonld(kind, page_data, sdata, extra=None):
    extra = extra or {}
    org = _org_node(sdata)
    org_id = org['@id']
    path = extra.get('path', '/')
    page_url = SITE_URL + path
    nodes = [org]
    ratings = load_ratings()  # real user ratings only; {} until 3+ exist
    if kind == 'home':
        nodes.append({
            '@type': 'WebSite', '@id': SITE_URL + '/#website',
            'url': SITE_URL + '/', 'name': org['name'],
            'publisher': {'@id': org_id},
        })
    webpage = {
        '@type': {
            'home': 'WebPage', 'about': 'AboutPage', 'services': 'CollectionPage',
            'service': 'WebPage', 'contact': 'ContactPage',
            'blog': 'Blog', 'post': 'BlogPosting',
            'tools': 'CollectionPage', 'tool': 'WebPage',
            'legal': 'WebPage',
        }[kind],
        '@id': page_url + '#webpage',
        'url': page_url,
        'name': page_data.get('seo_title') or page_data.get('title') or org['name'],
        'isPartOf': {'@id': SITE_URL + '/#website'} if kind == 'home' else {'@id': org_id},
    }
    if page_data.get('meta_description') or page_data.get('description'):
        webpage['description'] = page_data.get('meta_description') or page_data.get('description')
    if kind != 'post':
        # posts get their BlogPosting node from the dedicated branch below
        nodes.append(webpage)
    if kind != 'home':
        # BreadcrumbList on every public page except the homepage; crumbs
        # reflect the page's real path. No fake data — names come from the
        # page's own content.
        crumbs = [('Home', '/')]
        if kind in ('services', 'service'):
            crumbs.append(('Services', '/services/'))
        elif kind in ('blog', 'post'):
            crumbs.append(('Blog', '/blog/'))
        elif kind in ('tools', 'tool'):
            crumbs.append(('Free SEO Tools', '/tools/'))
        if kind == 'about':
            crumbs.append(('About', extra.get('path', '/about-us/')))
        elif kind == 'contact':
            crumbs.append(('Contact', extra.get('path', '/contact/')))
        elif kind == 'tool':
            crumbs.append((page_data.get('title') or 'Tool',
                           extra.get('path', '/')))
        elif kind == 'service':
            crumbs.append((page_data.get('title') or 'Service',
                           extra.get('path', '/')))
        elif kind == 'post':
            crumbs.append((extra.get('fm', {}).get('title') or 'Post',
                           extra.get('path', '/')))
        elif kind == 'legal':
            crumbs.append((page_data.get('hero_title') or 'Legal',
                           extra.get('path', '/')))
        nodes.append({
            '@type': 'BreadcrumbList',
            'itemListElement': [
                {'@type': 'ListItem', 'position': i + 1, 'name': name,
                 'item': SITE_URL + url_path}
                for i, (name, url_path) in enumerate(crumbs)
            ],
        })
    if kind == 'services':
        nodes.append({
            '@type': 'ItemList',
            'itemListElement': [
                {'@type': 'ListItem', 'position': i + 1,
                 'item': {'@type': 'Service', '@id': SITE_URL + '/services/%s/#service' % slug,
                          'name': title, 'url': SITE_URL + '/services/%s/' % slug,
                          'provider': {'@id': org_id}}}
                for i, (slug, title, _, _) in enumerate(_service_list())
            ],
        })
    elif kind == 'service':
        svc = {'@type': 'Service', '@id': page_url + '#service',
               'name': page_data.get('title'), 'url': page_url,
               'provider': {'@id': org_id}}
        if page_data.get('meta_description'):
            svc['description'] = page_data['meta_description']
        img = _abs_url(page_data.get('image'))
        if img:
            svc['image'] = img
        areas = []
        for a in (page_data.get('area_served') or []):
            if isinstance(a, dict):
                a = a.get('text') or a.get('name')
            if a:
                areas.append(str(a))
        if areas:
            svc['areaServed'] = [
                {'@type': 'City' if ',' in n else 'State', 'name': n}
                for n in areas]
        nodes.append(svc)
        faqs = [f for f in (page_data.get('faqs') or [])
                if isinstance(f, dict) and f.get('q') and f.get('a')]
        if faqs:
            nodes.append({
                '@type': 'FAQPage', '@id': page_url + '#faq',
                'mainEntity': [
                    {'@type': 'Question', 'name': f['q'],
                     'acceptedAnswer': {'@type': 'Answer', 'text': plain_md(f['a'])}}
                    for f in faqs],
            })
    elif kind == 'tools':
        nodes.append({
            '@type': 'ItemList',
            'itemListElement': [
                {'@type': 'ListItem', 'position': i + 1,
                 'item': {'@type': 'WebApplication',
                          '@id': SITE_URL + '/tools/%s/#tool' % slug,
                          'name': name, 'url': SITE_URL + '/tools/%s/' % slug,
                          'applicationCategory': 'SEO',
                          'operatingSystem': 'Web browser',
                          'offers': {'@type': 'Offer', 'price': '0', 'priceCurrency': 'USD'},
                          'provider': {'@id': org_id},
                          **_rating_node(ratings, slug)}}
                for i, (slug, name, _desc) in enumerate(FREE_TOOLS)
            ],
        })
    elif kind == 'blog':
        nodes.append({
            '@type': 'ItemList',
            'itemListElement': [
                {'@type': 'ListItem', 'position': i + 1,
                 'item': {'@type': 'BlogPosting',
                          '@id': SITE_URL + '/blog/%s/#article' % fm['slug'],
                          'headline': fm.get('title'),
                          'url': SITE_URL + '/blog/%s/' % fm['slug'],
                          'author': {'@type': 'Person',
                                     'name': (fm.get('author') or 'Vishesh Talwar').split(',')[0].strip(),
                                     'url': SITE_URL + '/about-us/'},
                          'datePublished': _iso_date_str(fm.get('date'))}}
                for i, fm in enumerate(extra.get('posts', []))
            ],
        })
    elif kind == 'post':
        fm = extra.get('fm', {})
        author = {'@id': org_id}
        if fm.get('author'):
            parts = [x.strip() for x in fm['author'].split(',', 1)]
            author = {'@type': 'Person', 'name': parts[0], 'url': SITE_URL + '/about-us/'}
            if len(parts) > 1:
                author['jobTitle'] = parts[1]
        article = {'@type': 'BlogPosting', '@id': page_url + '#article',
                   'headline': fm.get('title'), 'url': page_url,
                   'author': author, 'publisher': {'@id': org_id}}
        if fm.get('description'):
            article['description'] = fm['description']
        if fm.get('date'):
            article['datePublished'] = _iso_date_str(fm['date'])
        src = fm.get('_src')
        if src and os.path.exists(src):
            article['dateModified'] = _iso_mtime(src)
        img = _abs_url(fm.get('image'))
        if img:
            article['image'] = img
        nodes.append(article)
        faqs = parse_faqs_field(fm.get('faqs'))
        if faqs:
            nodes.append({
                '@type': 'FAQPage', '@id': page_url + '#faq',
                'mainEntity': [
                    {'@type': 'Question', 'name': f['q'],
                     'acceptedAnswer': {'@type': 'Answer', 'text': plain_md(f['a'])}}
                    for f in faqs],
            })
    if kind in ('tool', 'tools', 'home', 'blog', 'services'):
        # FAQPage from the page's own faqs (same shape as service pages).
        # 'home' included: the homepage faqs in home.yml are general
        # questions shown visibly on the page (render_home_faqs), so the
        # schema matches visible content, per Google's structured-data rules.
        faqs = [f for f in (page_data.get('faqs') or [])
                if isinstance(f, dict) and f.get('q') and f.get('a')]
        if faqs:
            nodes.append({
                '@type': 'FAQPage', '@id': page_url + '#faq',
                'mainEntity': [
                    {'@type': 'Question', 'name': f['q'],
                     'acceptedAnswer': {'@type': 'Answer', 'text': plain_md(f['a'])}}
                    for f in faqs],
            })
    if kind == 'tool':
        # The tool itself: free, runs in the browser, no sign-up.
        tool_slug = path.strip('/').split('/')[-1] if path.startswith('/tools/') else ''
        nodes.append({
            '@type': 'WebApplication', '@id': page_url + '#tool',
            'name': page_data.get('title'), 'url': page_url,
            'applicationCategory': 'SEO',
            'operatingSystem': 'Web browser',
            'offers': {'@type': 'Offer', 'price': '0', 'priceCurrency': 'USD'},
            'provider': {'@id': org_id},
            **_rating_node(ratings, tool_slug),
        })
    return {'@context': 'https://schema.org', '@graph': nodes}

def apply_schema(html, kind, page_data, sdata, extra=None):
    tag = ('<script type="application/ld+json">\n'
           + json.dumps(build_jsonld(kind, page_data, sdata, extra), indent=2)
           + '\n</script>')
    if '<script type="application/ld+json">' in html:
        html = re.sub(r'<script type="application/ld\+json">.*?</script>',
                      lambda m: tag, html, flags=re.S)
    else:
        html = html.replace('</head>', tag + '\n</head>', 1)
    return html


# ----------------------------------------------------------------------------
# Frontmatter
# ----------------------------------------------------------------------------
def parse_post(path):
    txt = open(path, encoding='utf-8').read()
    m = re.match(r'^---\n(.*?)\n---\n\n(.*)$', txt, re.S)
    if not m:
        raise ValueError('bad frontmatter: ' + path)
    fm = {}
    for line in m.group(1).split('\n'):
        k, v = line.split(':', 1)
        v = v.strip()
        if v.startswith('"') and v.endswith('"'): v = v[1:-1]
        fm[k.strip()] = v
    fm['body_md'] = m.group(2)
    fm['slug'] = fm.get('slug') or os.path.splitext(os.path.basename(path))[0]
    fm['date_obj'] = datetime.strptime(fm['date'], '%Y-%m-%d').date()
    fm['_src'] = path
    return fm

def display_date(d):
    return d.strftime('%b ') + str(d.day) + d.strftime(', %Y')

# ----------------------------------------------------------------------------
# Render
# ----------------------------------------------------------------------------
def wrap_article_sections(body_html):
    """Split article HTML into h2-led sections, each in a .reveal wrapper.

    Reuses the site's existing .reveal + IntersectionObserver motion (no new
    JS, no new CSS animation). The intro block before the first h2 is its
    own section. Only <h2 lines start a new section, so lists, blockquotes
    and <hr> stay intact inside their section.
    """
    sections, cur = [], []
    for ln in body_html.split('\n'):
        if ln.lstrip().startswith('<h2') and any(s.strip() for s in cur):
            sections.append(cur)
            cur = []
        cur.append(ln)
    if any(s.strip() for s in cur):
        sections.append(cur)
    out = []
    for sec in sections:
        out.append('<div class="post-sec reveal">')
        out.extend(sec)
        out.append('</div>')
    return '\n'.join(out)


def render_summary_box(fm):
    """Summary Box + Key Takeaways (Dec 15, 2026, reminder 55): a concise
    direct answer plus 3-4 takeaways at the top of service/blog content,
    so readers and AI systems get the page's main answer immediately.
    Content lives in frontmatter (summary_box / key_takeaways); service
    files use a YAML list of {text}, blog posts a ' ;; '-joined line
    (their frontmatter parser is line-based, like faqs)."""
    summary = str(fm.get('summary_box') or '').strip()
    if not summary:
        return ''
    raw = fm.get('key_takeaways') or []
    if isinstance(raw, str):
        takes = [t.strip() for t in raw.split(';;') if t.strip()]
    else:
        takes = []
        for t in raw:
            if isinstance(t, dict):
                t = t.get('text') or ''
            if str(t).strip():
                takes.append(str(t).strip())
    items = ''.join('<li>%s</li>' % htmlmod.escape(t) for t in takes)
    takes_html = ('<p class="summary-takes-title">Key takeaways</p>'
                  '<ul class="summary-takes">%s</ul>' % items) if items else ''
    return ('<aside class="summary-box" aria-label="Summary">'
            '<p class="summary-label">In short</p>'
            '<p class="summary-text">%s</p>%s</aside>'
            % (htmlmod.escape(summary), takes_html))


def render_post(fm):
    body_html = wrap_article_sections(md_to_html(fm['body_md']))
    body_indented = '\n'.join(('      ' + ln) if ln.strip() else ln for ln in body_html.split('\n'))
    meta = '<meta name="description" content="%s">' % htmlmod.escape(fm['description'], quote=True)
    hero = '<img class="post-hero-img" src="%s" alt="%s">' % (
        htmlmod.escape(fm['image'], quote=True), htmlmod.escape(fm.get('image_alt', ''), quote=True))
    if fm.get('seo_title'):
        out = PRE_TITLE + '<title>' + htmlmod.escape(str(fm['seo_title'])) + '</title>'
    else:
        out = PRE_TITLE + '<title>' + htmlmod.escape(fm['title']) + ' | VitalRank</title>'
    mid = MID_TEMPLATE
    mid = mid.replace('{META_DESC_TAG}', meta)
    mid = mid.replace('{HERO_IMG_TAG}', hero)
    mid = mid.replace('{DATE_PILL}', '<span class="date-pill-hero">' + display_date(fm['date_obj']) + '</span>')
    author_html = ('\n        <p class="post-author">By ' + htmlmod.escape(fm['author']) + '</p>') if fm.get('author') else ''
    mid = mid.replace('{H1_TAG}', '<h1>' + htmlmod.escape(fm['title']) + '</h1>' + author_html)
    author_box = ''
    if fm.get('author_bio'):
        author_box = ('\n    <div class="author-box reveal">\n      <p class="author-box-title">About the author</p>\n      <p>' + htmlmod.escape(fm['author_bio']) + ' <a href="/about-us/">More about Vishesh</a></p>\n    </div>')
    faq_html = ''
    faqs = parse_faqs_field(fm.get('faqs'))
    if faqs:
        parts = ['\n    <section class="post-faq reveal">\n      <div class="faq-sec">\n      <div class="label reveal">FAQs</div>\n      <h2>Frequently Asked Questions</h2>']
        for f in faqs:
            parts.append('      <details class="faq-item"><summary>' + htmlmod.escape(f['q']) + '</summary><p>' + htmlmod.escape(f['a']) + '</p></details>')
        parts.append('      </div>\n    </section>')
        faq_html = '\n'.join(parts)
    tools_items = tools_section_items(sum(ord(c) for c in fm['slug']))
    tools_html = ('\n    <div class="other-tools">\n    <h2 class="section-title reveal" style="margin-top:64px">Check our tools</h2>\n'
                  '    <ul class="other-tools-list reveal">\n      ' + tools_items + '</ul>\n    </div>')
    summary_html = render_summary_box(fm)
    if summary_html:
        summary_html = '      ' + summary_html + '\n'
    out += mid + '<article class="article-single">\n' + summary_html + body_indented + '\n    </article>' + faq_html + author_box + tools_html + POST_ARTICLE
    return out

def render_index(posts):
    cards = []
    for fm in posts:
        cards.append(
            '      <a class="blog-card reveal" href="/blog/%s/" aria-label="%s">\n'
            '        <img src="%s" alt="%s">\n'
            '        <span class="date-pill">%s</span>\n'
            '      </a>' % (
                fm['slug'],
                htmlmod.escape(fm['title'], quote=True),
                htmlmod.escape(fm['image'], quote=True),
                htmlmod.escape(fm.get('card_alt', fm.get('image_alt', '')), quote=True),
                display_date(fm['date_obj'])))
    return INDEX_PRE + '\n'.join(cards) + '\n    ' + INDEX_POST

PAGE_MAP = {
    'index.html': 'content/pages/home.yml',
    'about-us/index.html': 'content/pages/about.yml',
    'services/index.html': 'content/pages/services.yml',
    'contact/index.html': 'content/pages/contact.yml',
    'privacy-policy/index.html': 'content/pages/privacy-policy.yml',
    'terms-of-service/index.html': 'content/pages/terms-of-service.yml',
    'cookie-policy/index.html': 'content/pages/cookie-policy.yml',
    'tools/index.html': 'content/pages/tools.yml',
    'tools/faq-schema-generator/index.html': 'content/pages/faq-schema-generator.yml',
    'tools/geo-question-keyword-generator/index.html': 'content/pages/geo-question-keyword-generator.yml',
    'tools/ai-citation-score/index.html': 'content/pages/ai-citation-score.yml',
    'tools/voice-search-checker/index.html': 'content/pages/voice-search-checker.yml',
    'tools/meta-title-description-checker/index.html': 'content/pages/meta-title-description-checker.yml',
    'tools/ai-crawler-checker/index.html': 'content/pages/ai-crawler-checker.yml',
    'tools/llms-txt-generator/index.html': 'content/pages/llms-txt-generator.yml',
    'tools/ai-overview-readiness-checker/index.html': 'content/pages/ai-overview-readiness-checker.yml',
    'tools/seo-roi-calculator/index.html': 'content/pages/seo-roi-calculator.yml',
}

PAGE_KIND = {
    'index.html': 'home',
    'about-us/index.html': 'about',
    'services/index.html': 'services',
    'contact/index.html': 'contact',
    'privacy-policy/index.html': 'legal',
    'terms-of-service/index.html': 'legal',
    'cookie-policy/index.html': 'legal',
    'tools/index.html': 'tools',
    'tools/faq-schema-generator/index.html': 'tool',
    'tools/geo-question-keyword-generator/index.html': 'tool',
    'tools/ai-citation-score/index.html': 'tool',
    'tools/voice-search-checker/index.html': 'tool',
    'tools/meta-title-description-checker/index.html': 'tool',
    'tools/ai-crawler-checker/index.html': 'tool',
    'tools/llms-txt-generator/index.html': 'tool',
    'tools/ai-overview-readiness-checker/index.html': 'tool',
    'tools/seo-roi-calculator/index.html': 'tool',
}

# Free tools shipped on the site: (url slug, display name) — used for the
# Tools hub ItemList schema and the hub page's tool cards.
FREE_TOOLS = [
    ('faq-schema-generator', 'Free FAQ Schema Generator', 'Turn questions and answers into valid FAQPage JSON-LD.'),
    ('geo-question-keyword-generator', 'GEO Question Keyword Generator', 'Turn one keyword into the questions people ask AI search.'),
    ('ai-citation-score', 'AI Citation Score', 'Check whether your content has the signals AI answers cite.'),
    ('voice-search-checker', 'Free Voice Search Checker', 'Check whether your content is written for voice search.'),
    ('meta-title-description-checker', 'Meta Title & Description Checker', 'Check title and description length, width, and the Google preview.'),
    ('ai-crawler-checker', 'Free AI Crawler Checker', 'Check whether AI crawlers can reach your site.'),
    ('llms-txt-generator', 'Free llms.txt Generator', 'Generate an llms.txt file for your site.'),
    ('ai-overview-readiness-checker', 'Free AI Overview Readiness Checker', 'Check whether your content is structured for Google AI Overviews.'),
    ('seo-roi-calculator', 'Free SEO ROI Calculator', 'Forecast SEO revenue, ROI %, and payback month.'),
]

def tools_section_items(offset, count=4):
    """Tool links for the 'Check our tools' sections: 4 rotating tools plus
    a hub link. (Dec 8, 2026 trim, Vishesh: internal linking was overdone —
    every service/blog page listed all 9 tools and every tool page the
    other 8, 144 templated links. Rotation keeps each page's set different
    and spreads inbound links evenly across the tools.)"""
    n = len(FREE_TOOLS)
    picked = [FREE_TOOLS[(offset + i) % n] for i in range(min(count, n))]
    items = ''.join(
        '<li><a href="/tools/%s/">%s</a> \u2014 %s</li>\n      '
        % (t_slug, htmlmod.escape(t_name), htmlmod.escape(t_desc))
        for t_slug, t_name, t_desc in picked)
    items += ('<li><a href="/tools/">All %d free SEO tools</a> \u2014 browse the full toolkit</li>\n      ' % n)
    return items

RATINGS_MIN_COUNT = 3  # a tool shows aggregateRating only after 3 real ratings


def _hidden_dir():
    """Goal workspace hidden_files/ (vendored minifiers, ratings data)."""
    for cand in (os.path.join(os.path.dirname(os.path.realpath(__file__)), '..', '..', 'hidden_files'),
                 os.path.join(ROOT, '..', '..', 'hidden_files')):
        if os.path.exists(os.path.join(cand, 'jsmin.py')):
            return cand
    return None


def load_ratings():
    """Real user ratings collected by the tool-rating widget (Netlify Forms),
    aggregated by hidden_files/ratings-sync.py into hidden_files/ratings.json.
    Returns {slug: {'count': n, 'average': x}} for tools with at least
    RATINGS_MIN_COUNT ratings — {} when nothing is recorded yet, so an
    aggregateRating is never invented. (Dec 7, 2026, Vishesh: ratings must
    be real; no fake 5 stars in schema.)"""
    d = _hidden_dir()
    if not d:
        return {}
    try:
        data = json.load(open(os.path.join(d, 'ratings.json'), encoding='utf-8'))
    except Exception:
        return {}
    out = {}
    for slug, v in (data.get('tools') or {}).items():
        try:
            count = int(v.get('count', 0)); avg = float(v.get('average', 0))
        except Exception:
            continue
        if count >= RATINGS_MIN_COUNT and 1 <= avg <= 5:
            out[slug] = {'count': count, 'average': round(avg, 1)}
    return out


def _rating_node(ratings, slug):
    r = ratings.get(slug)
    if not r:
        return {}
    return {'aggregateRating': {'@type': 'AggregateRating',
                                'ratingValue': r['average'], 'bestRating': 5,
                                'reviewCount': r['count']}}


def _url_path(rel):
    return '/' if rel == 'index.html' else '/' + rel[:-len('/index.html')] + '/'

# Base URL used for sitemap.xml, canonicals, and share tags.
# TODO: switch to the real domain (e.g. https://vitalrankdigital.com) once connected.
SITE_URL = 'https://www.vitalrankdigital.com'

def build_assets():
    """Minify the site's JS/CSS on every build (Dec 7, 2026: Semrush flagged
    /script.js unminified on all 26 pages). Sources live in script.src.js /
    style.src.css and are NEVER edited in place; the minified output is
    written to script.js / style.css, so page references never change.
    Minifiers are vendored in hidden_files/ (jsmin, rcssmin — both MIT) so
    the build never depends on a pip install. If minification ever fails,
    the sources are copied through unminified rather than breaking the build.
    """
    hidden = _hidden_dir()
    jsmin_fn = cssmin_fn = None
    if hidden and hidden not in sys.path:
        sys.path.insert(0, hidden)
    try:
        from jsmin import jsmin as jsmin_fn
        from rcssmin import cssmin as cssmin_fn
    except Exception as e:
        print('minifiers unavailable (%s); copying sources unminified' % e)
    for src_name, out_name, fn in (('script.src.js', 'script.js', jsmin_fn),
                                   ('style.src.css', 'style.css', cssmin_fn)):
        src = open(os.path.join(ROOT, src_name), encoding='utf-8').read()
        out = fn(src) if fn else src
        open(os.path.join(ROOT, out_name), 'w', encoding='utf-8').write(out)
        print('wrote %s (%d -> %d bytes%s)' % (out_name, len(src), len(out),
              ', minified' if fn else ', unminified fallback'))


def build_sitemap(posts):
    """Regenerate the sitemap set Yoast-style: sitemap.xml is an index that
    points at one child sitemap per content type (page / service / post),
    each derived from the same sources the build uses, so any new or removed
    page is reflected automatically on the next build."""
    groups = {'page': [], 'service': [], 'post': []}
    def add(group, url_path, src_path, priority, changefreq):
        if src_path and os.path.exists(src_path):
            lastmod = date.fromtimestamp(os.path.getmtime(src_path)).isoformat()
        else:
            lastmod = date.today().isoformat()
        groups[group].append((url_path, lastmod, priority, changefreq))
    for rel, content_path in PAGE_MAP.items():
        url_path = '/' if rel == 'index.html' else '/' + rel[:-len('/index.html')] + '/'
        add('page', url_path, os.path.join(ROOT, content_path),
            '1.0' if rel == 'index.html' else '0.8', 'weekly')
    add('page', '/blog/', os.path.join(ROOT, 'content', 'pages', 'blog.yml'),
        '0.7', 'weekly')
    for md_path in sorted(glob.glob(os.path.join(ROOT, 'content', 'services', '*.md'))):
        slug = os.path.splitext(os.path.basename(md_path))[0]
        if os.path.exists(os.path.join(ROOT, 'services', slug, 'index.html')):
            add('service', '/services/%s/' % slug, md_path, '0.8', 'monthly')
    for fm in posts:
        add('post', '/blog/%s/' % fm['slug'], fm.get('_src'), '0.6', 'monthly')

    def urlset(entries):
        lines = ['<?xml version="1.0" encoding="UTF-8"?>',
                 '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
        for url_path, lastmod, priority, changefreq in entries:
            lines.append('  <url>')
            lines.append('    <loc>%s%s</loc>' % (SITE_URL, url_path))
            lines.append('    <lastmod>%s</lastmod>' % lastmod)
            lines.append('    <changefreq>%s</changefreq>' % changefreq)
            lines.append('    <priority>%s</priority>' % priority)
            lines.append('  </url>')
        lines.append('</urlset>')
        return '\n'.join(lines) + '\n'

    total = 0
    children = []
    for group in ('page', 'service', 'post'):
        entries = groups[group]
        fname = '%s-sitemap.xml' % group
        if not entries:
            # No urls in this group: remove a stale child file from an
            # earlier build, so a deleted page never stays in a sitemap.
            stale = os.path.join(ROOT, fname)
            if os.path.exists(stale):
                os.remove(stale)
                print('removed stale %s (no urls)' % fname)
            continue
        open(os.path.join(ROOT, fname), 'w', encoding='utf-8').write(urlset(entries))
        children.append((fname, max(e[1] for e in entries)))
        total += len(entries)
        print('wrote %s (%d urls)' % (fname, len(entries)))
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for fname, lastmod in children:
        lines.append('  <sitemap>')
        lines.append('    <loc>%s/%s</loc>' % (SITE_URL, fname))
        lines.append('    <lastmod>%s</lastmod>' % lastmod)
        lines.append('  </sitemap>')
    lines.append('</sitemapindex>')
    open(os.path.join(ROOT, 'sitemap.xml'), 'w', encoding='utf-8').write(
        '\n'.join(lines) + '\n')
    print('wrote sitemap.xml (index, %d urls total)' % total)
    # keep robots.txt pointing at the sitemap
    robots_path = os.path.join(ROOT, 'robots.txt')
    sitemap_line = 'Sitemap: %s/sitemap.xml' % SITE_URL
    if os.path.exists(robots_path):
        robots = open(robots_path, encoding='utf-8').read()
        if 'Sitemap:' in robots:
            robots = re.sub(r'^Sitemap:.*$', sitemap_line, robots, flags=re.M)
        else:
            robots = robots.rstrip('\n') + '\n\n' + sitemap_line + '\n'
        open(robots_path, 'w', encoding='utf-8').write(robots)
        print('updated robots.txt')

def build_llms_txt(posts):
    """Regenerate llms.txt from the same sources the build uses, so a new or
    removed post, service, or tool is reflected automatically on the next
    build. (Dec 7, 2026: the file was hand-written and static — it still
    listed the deleted dummy blog post while the two new posts were missing.)
    Link text comes from each page's own frontmatter, so nothing is invented.
    """
    def one(name, url_path, desc):
        return '- [%s](%s%s): %s' % (name, SITE_URL, url_path, desc)
    def page_meta(page):
        """Read a hub/company description from that page's own meta, so a
        meta edit can never leave llms.txt describing the page differently.
        Fail the build loudly rather than publishing a stale/empty line."""
        yml_path = os.path.join(ROOT, 'content', 'pages', page + '.yml')
        meta = (load_yaml_file(yml_path).get('meta_description') or '').strip()
        if not meta:
            raise ValueError('llms.txt: missing meta_description in %s' % yml_path)
        return meta
    lines = ['# VitalRank', '',
             '> %s The agency is founder-led by SEO strategist Vishesh Talwar, with 6+ years of experience across agency, in-house, and freelance work, including AI-first search strategy for Lyca Mobile Group in the US market and SEO, GEO, and AEO programs for 30+ clients at Conduit Digital.' % page_meta('home'),
             '', '## Services', '']
    lines.append(one('AI SEO Services', '/services/', page_meta('services')))
    svc_order = ['seo-consulting-services', 'technical-seo-services',
                 'enterprise-seo-services-for-large-sites', 'b2b-seo-services',
                 'local-seo-services', 'ecommerce-seo-services']
    seen = set()
    for slug in svc_order:
        md_path = os.path.join(ROOT, 'content', 'services', slug + '.md')
        if not os.path.exists(md_path):
            continue
        fm, _body = load_service_md(md_path)
        seen.add(slug)
        lines.append(one(fm.get('title', slug), '/services/%s/' % slug, fm.get('meta_description', '')))
    for md_path in sorted(glob.glob(os.path.join(ROOT, 'content', 'services', '*.md'))):
        slug = os.path.splitext(os.path.basename(md_path))[0]
        if slug in seen:
            continue
        fm, _body = load_service_md(md_path)
        lines.append(one(fm.get('title', slug), '/services/%s/' % slug, fm.get('meta_description', '')))
    lines += ['', '## Free SEO Tools', '']
    lines.append(one('Free SEO Tools', '/tools/', page_meta('tools')))
    for slug, name, _short in FREE_TOOLS:
        yml_path = os.path.join(ROOT, 'content', 'pages', slug + '.yml')
        desc = ''
        if os.path.exists(yml_path):
            desc = load_yaml_file(yml_path).get('meta_description', '') or ''
        lines.append(one(name, '/tools/%s/' % slug, desc))
    lines += ['', '## Company', '',
              one('About VitalRank', '/about-us/', page_meta('about')),
              one('Contact VitalRank', '/contact/', page_meta('contact')),
              one('Blog', '/blog/', page_meta('blog'))]
    # Areas Served (Dec 8, 2026, Vishesh): the same area_served list the
    # schema uses (Local SEO page frontmatter), so llms.txt, schema and
    # visible copy never drift apart. Helps LLMs connect VitalRank to the
    # places it serves.
    try:
        fm, _ = load_service_md(os.path.join(
            ROOT, 'content', 'services', 'local-seo-services.md'))
        areas = []
        for a in (fm.get('area_served') or []):
            if isinstance(a, dict):
                a = a.get('text') or a.get('name')
            if a:
                areas.append(str(a))
    except Exception:
        areas = []
    if areas:
        cities = [a.split(',')[0].strip() for a in areas if ',' in a]
        states = [a for a in areas if ',' not in a]
        # "New York, NY" reads better as "New York City" in prose.
        cities = ['New York City' if c == 'New York' else c for c in cities]
        def join_and(items):
            if not items:
                return ''
            if len(items) == 1:
                return items[0]
            if len(items) == 2:
                return items[0] + ' and ' + items[1]
            return ', '.join(items[:-1]) + ', and ' + items[-1]
        lines += ['', '## Areas Served', '',
                  'VitalRank is based in East Windsor, NJ, and serves businesses across %s, including %s.'
                  % (join_and(states), join_and(cities))]
    lines += ['', '## Blog', '']
    for fm in posts:
        lines.append(one(fm['title'], '/blog/%s/' % fm['slug'], fm.get('description', '')))
    # Entity map (Dec 15, 2026, reminder 54): machine-readable entity data,
    # linked here so AI crawlers can discover it.
    lines += ['', '## Entity Map', '',
              one('VitalRank Entity Map', '/entitymap.json',
                  'Machine-readable entity data for VitalRank: founder, services, tools, areas served, and contact.')]
    open(os.path.join(ROOT, 'llms.txt'), 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    print('wrote llms.txt (%d blog posts)' % len(posts))


def regenerate_tool_faqs(html, kind, page_data):
    """Regenerate the visible FAQ list on tool + hub pages from the yml.

    The build already regenerates FAQPage schema from the yml on every
    build, but the visible <details> list used to be static HTML — edits
    to the yml never reached it. This keeps the two in sync automatically,
    using the same escaping as build_service.
    """
    if kind not in ('tool', 'tools'):
        return html
    faqs = [f for f in (page_data.get('faqs') or [])
            if isinstance(f, dict) and f.get('q') and f.get('a')]
    if not faqs:
        return html
    anchor = '<p class="reveal" style="margin-top:40px">'
    if anchor not in html:
        print('  WARNING: no related-links anchor; visible FAQs left as-is')
        return html
    html = re.sub(r'<div class="faq-sec">.*?</details>\s*</div>', '', html, count=1, flags=re.S)
    items = ''.join(
        '<details class="faq-item"><summary>%s</summary><p>%s</p></details>'
        % (htmlmod.escape(str(f['q'])), htmlmod.escape(str(f['a'])))
        for f in faqs)
    section = ('<div class="faq-sec"><div class="label reveal">FAQs</div><h2>Frequently Asked Questions</h2>'
               + items + '</div>')
    i = html.find(anchor)
    return html[:i] + section + '\n    ' + html[i:]

def render_home_faqs(html, kind, page_data):
    """Visible FAQ section on the homepage, regenerated from home.yml.

    Same markup as service/tool pages (<div class="faq-sec"> with
    <details class="faq-item">), wrapped in a section/container so it
    matches the site's layout. Placed after the blog section and before
    the CTA + footer band. The band is re-rendered by inject_chrome on
    every build starting at '<div class="band" ...>', so the section is
    inserted before the '<!-- CTA + FOOTER -->' comment (or the band div
    as fallback) and survives rebuilds; any previous copy is stripped
    first, so rebuilds stay idempotent. The matching FAQPage schema
    comes from build_jsonld (kind 'home').
    """
    if kind != 'home':
        return html
    faqs = [f for f in (page_data.get('faqs') or [])
            if isinstance(f, dict) and f.get('q') and f.get('a')]
    # Strip the previous copy AND the blank lines around it, replacing
    # them with exactly one blank line: otherwise the '\n\n' added on
    # insert would pile up before the section on every rebuild.
    html = re.sub(r'\n*<section class="section home-faq-sec"(?: style="[^"]*")?>.*?</section>\n*',
                  '\n\n', html, count=1, flags=re.S)
    if not faqs:
        return html
    items = ''.join(
        '<details class="faq-item"><summary>%s</summary><p>%s</p></details>'
        % (htmlmod.escape(str(f['q'])), inline_md(str(f['a'])))
        for f in faqs)
    # padding-top:0 — the blog section above already ends with full section
    # padding, so a second 76px here was a 152px double gap (Vishesh, Dec 8).
    section = ('<section class="section home-faq-sec" style="padding-top:0">\n  <div class="container">\n    '
               '<div class="faq-sec"><div class="label reveal">FAQs</div>'
               '<h2>Frequently Asked Questions</h2>'
               + items + '</div>\n  </div>\n</section>')
    for anchor in ('<!-- CTA + FOOTER -->',
                   '<div class="band" style="padding-bottom:24px">'):
        if anchor in html:
            i = html.find(anchor)
            return html[:i] + section + '\n\n' + html[i:]
    print('  WARNING: no CTA-band anchor; homepage FAQs left out')
    return html

def render_blog_faqs(html, blog_data):
    """Visible FAQ section on the blog hub, regenerated from blog.yml.

    Same markup as the homepage FAQ section; inserted before the CTA band
    that inject_chrome renders, previous copy stripped first so rebuilds
    stay idempotent. Matching FAQPage schema comes from build_jsonld
    (kind 'blog'). Added Dec 8, 2026 (keyword/E-E-A-T audit fix 4).
    """
    faqs = [f for f in (blog_data.get('faqs') or [])
            if isinstance(f, dict) and f.get('q') and f.get('a')]
    html = re.sub(r'\n*<section class="section blog-faq-sec"(?: style="[^"]*")?>.*?</section>\n*',
                  '\n\n', html, count=1, flags=re.S)
    if not faqs:
        return html
    items = ''.join(
        '<details class="faq-item"><summary>%s</summary><p>%s</p></details>'
        % (htmlmod.escape(str(f['q'])), htmlmod.escape(str(f['a'])))
        for f in faqs)
    # padding-top:0 — the post-list section above already ends with full
    # section padding (same double-gap fix as the homepage FAQ section).
    section = ('<section class="section blog-faq-sec" style="padding-top:0">\n  <div class="container">\n    '
               '<div class="faq-sec"><div class="label reveal">FAQs</div><h2>Frequently Asked Questions</h2>'
               + items + '</div>\n  </div>\n</section>')
    anchor = '<div class="band" style="padding-bottom:24px">'
    if anchor in html:
        i = html.find(anchor)
        return html[:i] + section + '\n\n' + html[i:]
    print('  WARNING: no CTA-band anchor; blog hub FAQs left out')
    return html

def render_services_faqs(html, kind, page_data):
    """Visible FAQ section on the services hub, regenerated from
    services.yml. Same markup/anchor pattern as the blog hub; matching
    FAQPage schema comes from build_jsonld (kind 'services'). Added
    Dec 14, 2026 (value audit fix 1 — the hub was the thinnest money
    page; FAQs deepen it and dilute card-title keyword density)."""
    if kind != 'services':
        return html
    faqs = [f for f in (page_data.get('faqs') or [])
            if isinstance(f, dict) and f.get('q') and f.get('a')]
    html = re.sub(r'\n*<section class="section services-faq-sec"(?: style="[^"]*")?>.*?</section>\n*',
                  '\n\n', html, count=1, flags=re.S)
    if not faqs:
        return html
    items = ''.join(
        '<details class="faq-item"><summary>%s</summary><p>%s</p></details>'
        % (htmlmod.escape(str(f['q'])), htmlmod.escape(str(f['a'])))
        for f in faqs)
    section = ('<section class="section services-faq-sec" style="padding-top:0">\n  <div class="container">\n    '
               '<div class="faq-sec"><div class="label reveal">FAQs</div><h2>Frequently Asked Questions</h2>'
               + items + '</div>\n  </div>\n</section>')
    anchor = '<div class="band" style="padding-bottom:24px">'
    if anchor in html:
        i = html.find(anchor)
        return html[:i] + section + '\n\n' + html[i:]
    print('  WARNING: no CTA-band anchor; services hub FAQs left out')
    return html

def render_tool_qa(html, kind, page_data):
    """Render the trending-question Q&A content section on tool pages
    from the yml `qa` list (same {q, a} shape as faqs).

    The answers are the same text as the matching FAQ answers, so one
    yml edit updates both the content section and the FAQ. The section
    goes right after "How to use it" (before the methodology heading
    when the page has one), never targeting a question another tool
    page owns as its primary keyword.
    """
    if kind not in ('tool', 'tools'):
        return html
    qa = [f for f in (page_data.get('qa') or [])
          if isinstance(f, dict) and f.get('q') and f.get('a')]
    html = re.sub(r'<div class="qa-sec">.*?</div>\n?', '', html, count=1, flags=re.S)
    if not qa:
        return html
    items = ''.join(
        '<h2 class="section-title reveal" style="margin-top:64px">%s</h2>\n    <p class="reveal">%s</p>\n    '
        % (htmlmod.escape(str(f['q'])), htmlmod.escape(str(f['a'])))
        for f in qa)
    section = '<div class="qa-sec">\n    ' + items + '</div>\n\n    '
    method_anchor = '    <h2 class="section-title reveal" style="margin-top:64px"><!-- cms:s:method_title -->'
    if method_anchor in html:
        i = html.find(method_anchor)
        return html[:i] + section + html[i:]
    faq_anchor = '<div class="faq-sec">'
    if faq_anchor in html:
        i = html.find(faq_anchor)
        return html[:i] + section + html[i:]
    print('  WARNING: no anchor for Q&A section; qa left out')
    return html

def render_tool_cta(html, kind, page_data):
    """Per-tool CTA band: same element/theme/classes as the site-wide band,
    but the headline + button text come from the page yml (cta_title /
    cta_button). The shared band is re-rendered from the template on every
    build with the site defaults, so this runs after apply_markers and
    swaps the markers to the page-level keys with the tailored copy.
    Pages without cta_title keep the standard band.
    """
    if kind != 'tool':
        return html
    title = (page_data.get('cta_title') or '').strip()
    button = (page_data.get('cta_button') or '').strip()
    if not title and not button:
        return html
    if title:
        html = re.sub(r'<!-- cms:s:site\.cta_title -->.*?<!-- /cms -->',
                      lambda m: '<!-- cms:s:cta_title -->' + htmlmod.escape(title, quote=False) + '<!-- /cms -->',
                      html, count=1, flags=re.S)
    if button:
        html = re.sub(r'<!-- cms:s:site\.cta_button -->.*?<!-- /cms -->',
                      lambda m: '<!-- cms:s:cta_button -->' + htmlmod.escape(button, quote=False) + '<!-- /cms -->',
                      html, count=1, flags=re.S)
    return html

def render_other_tools(html, kind, rel):
    """'Check our other tools as well' section at the bottom of tool pages.

    Template-level: built from FREE_TOOLS on every build, so a future tool
    added to FREE_TOOLS appears here automatically. Shows the 4 tools after
    the current one in FREE_TOOLS order (rotating; the current page is
    never included) plus a hub link — trimmed Dec 8, 2026 from all 8 other
    tools. Placed after the related-links paragraph (and the Last
    updated line), before the CTA band / footer. Not added to the hub —
    the hub already lists every tool.
    """
    if kind != 'tool':
        return html
    slug = rel.split('/')[1] if rel.startswith('tools/') else None
    if not slug:
        return html
    html = re.sub(r'<div class="other-tools">.*?</div>\n?', '', html, count=1, flags=re.S)
    idx = [t[0] for t in FREE_TOOLS].index(slug)
    items = tools_section_items(idx + 1)
    section = ('<div class="other-tools">\n    <h2 class="section-title reveal" style="margin-top:64px">Check our other tools as well</h2>\n'
               '    <ul class="other-tools-list reveal">\n      ' + items + '</ul>\n    </div>\n\n    ')
    m = re.search(r'<p class="tool-updated[^>]*>.*?</p>', html)
    if m:
        i = m.end()
        return html[:i] + '\n    ' + section + html[i:]
    rel_anchor = '<p class="reveal" style="margin-top:40px">'
    if rel_anchor in html:
        i = html.find(rel_anchor)
        j = html.find('</p>', i) + len('</p>')
        return html[:j] + '\n    ' + section + html[j:]
    print('  WARNING: no anchor for other-tools section; section left out')
    return html

def render_service_tools(html, slug):
    """'Check our tools as well' section at the bottom of service pages.

    Same idea as render_other_tools on tool pages, but for service pages:
    4 rotating tools plus a hub link (trimmed Dec 8, 2026 from all 9).
    Template-level: built from FREE_TOOLS on every build, so a
    future tool added to FREE_TOOLS appears here automatically. Placed
    after the FAQ section, before the CTA band. The previous section is
    removed and re-inserted on every build, consuming exactly the
    whitespace the insertion adds, so rebuilds stay byte-stable.
    """
    html = re.sub(r'\n *<div class="other-tools">.*?</div>', '', html, count=1, flags=re.S)
    items = tools_section_items(sum(ord(c) for c in slug))
    section = ('<div class="other-tools">\n    <h2 class="section-title reveal" style="margin-top:64px">Check our tools as well</h2>\n'
               '    <ul class="other-tools-list reveal">\n      ' + items + '</ul>\n    </div>')
    m = re.search(r'<div class="faq-sec">.*?</details>\s*</div>', html, flags=re.S)
    if m:
        i = m.end()
        return html[:i] + '\n    ' + section + html[i:]
    anchor = '<section class="cta-band">'
    if anchor in html:
        i = html.find(anchor)
        return html[:i] + section + '\n    ' + html[i:]
    print('  WARNING: no anchor for service-tools section; section left out')
    return html

def render_tool_rating(html, kind, rel):
    """Real star-rating widget on every tool page (Dec 7, 2026, Vishesh:
    ratings must be real, never invented). The widget is a Netlify Form
    ("tool-rating"): a visitor picks 1-5 stars, optionally adds a name and
    a one-line review, and submits — the submission is recorded in Netlify
    Forms. The average shown here comes from hidden_files/ratings.json at
    build time; hidden_files/ratings-sync.py refreshes that file from the
    form's submissions, and the schema aggregateRating updates on the next
    build (only once a tool has 3+ real ratings). The form itself registers
    with Netlify at deploy time from this markup — do not remove it.
    Rebuilt idempotently: the old widget (between its markers) is removed
    before the fresh one is inserted."""
    if kind != 'tool':
        return html
    slug = rel.split('/')[1] if rel.startswith('tools/') else None
    if not slug:
        return html
    html = re.sub(r'<!-- tool-rating:start -->.*?<!-- tool-rating:end -->\n?',
                  '', html, count=1, flags=re.S)
    ratings = load_ratings()
    r = ratings.get(slug)
    if r:
        avg_line = ('<p class="tool-rating-avg">\u2605 %.1f out of 5 \u00b7 %d rating%s</p>'
                    % (r['average'], r['count'], 's' if r['count'] != 1 else ''))
    else:
        avg_line = '<p class="tool-rating-avg">No ratings yet \u2014 be the first to rate this tool.</p>'
    stars = ''.join(
        '<button type="button" data-rating="%d" aria-label="%d star%s">\u2605</button>'
        % (n, n, 's' if n != 1 else '') for n in range(1, 6))
    section = (
        '<!-- tool-rating:start -->\n'
        '    <section class="tool-rating reveal" aria-label="Rate this tool">\n'
        '      <h2 class="section-title">Rate this tool</h2>\n'
        '      ' + avg_line + '\n'
        '      <form class="tool-rating-form" name="tool-rating" method="POST" data-netlify="true" netlify-honeypot="bot-field">\n'
        '        <input type="hidden" name="form-name" value="tool-rating">\n'
        '        <input type="hidden" name="tool" value="%s">\n'
        '        <input type="hidden" name="rating" value="">\n'
        '        <p class="tool-rating-stars" role="radiogroup" aria-label="Your rating">%s</p>\n'
        '        <p class="tool-rating-field"><label for="tr-name">Your name <span>(optional)</span></label>\n'
        '        <input id="tr-name" name="name" type="text" autocomplete="name" maxlength="80"></p>\n'
        '        <p class="tool-rating-field"><label for="tr-comment">What did you think? <span>(optional)</span></label>\n'
        '        <textarea id="tr-comment" name="comment" rows="2" maxlength="500" placeholder="One line is enough"></textarea></p>\n'
        '        <p hidden><label>Leave this empty: <input name="bot-field" type="text"></label></p>\n'
        '        <button class="btn btn-solid tool-rating-submit" type="submit">Submit rating</button>\n'
        '        <p class="tool-rating-note" hidden></p>\n'
        '      </form>\n'
        '    </section>\n'
        '    <!-- tool-rating:end -->') % (slug, stars)
    m = re.search(r'<div class="faq-sec">.*?</details>\s*</div>', html, flags=re.S)
    if m:
        i = m.end()
        return html[:i] + '\n    ' + section + html[i:]
    anchor = '<section class="cta-band">'
    if anchor in html:
        i = html.find(anchor)
        return html[:i] + section + '\n    ' + html[i:]
    print('  WARNING: no anchor for tool-rating section; section left out')
    return html


def render_embedded_form(html, form_name, source):
    """Embedded contact form in the CTA band (Vishesh, Dec 14, 2026,
    reminder 46 — HeyTony 'embed your forms' hack). Homepage form name
    "contact-home", service pages "contact-service" (hidden source field
    carries the service slug), main contact page keeps "contact" — three
    separate Netlify forms so leads are attributable by source. Chrome is
    re-rendered every build, so this replace is idempotent. New forms
    register with Netlify at the next deploy; email notification hooks for
    them must be added after that deploy (same as the contact form's)."""
    section = (
        '<div class="cta-form-grid">\n'
        '      <div class="cta-form-copy">\n'
        '        <h2 class="reveal">Ready to rank higher on Google &amp; AI search?</h2>\n'
        '        <p>Tell us about your goals — we reply within one business day. '
        'No long contracts, clear monthly reporting.</p>\n'
        '        <ul class="cta-form-points">\n'
        '          <li>Free 30-min intro call</li>\n'
        '          <li>Founder-led, no hand-offs</li>\n'
        '        </ul>\n'
        '      </div>\n'
        '      <form class="embedded-form" name="%s" method="post" action="/contact/" '
        'data-netlify="true" netlify-honeypot="bot-field">\n'
        '        <input type="hidden" name="form-name" value="%s">\n'
        '        <input type="hidden" name="source" value="%s">\n'
        '        <input type="hidden" name="device" value="">\n'
        '        <input type="hidden" name="page_url" value="">\n'
        '        <input type="hidden" name="referrer" value="">\n'
        '        <input type="hidden" name="utm_parameters" value="">\n'
        '        <input type="hidden" name="submitted_time" value="">\n'
        '        <input type="hidden" name="language" value="">\n'
        '        <input type="hidden" name="landing_page_first_page_seen" value="">\n'
        '        <p style="display:none"><label>Don\'t fill this out: '
        '<input name="bot-field" tabindex="-1" autocomplete="off"></label></p>\n'
        '        <label for="ef-name-%s">Your name</label>\n'
        '        <input type="text" id="ef-name-%s" name="name" placeholder="Your name" '
        'autocomplete="name" required>\n'
        '        <label for="ef-email-%s">Work email</label>\n'
        '        <input type="email" id="ef-email-%s" name="email" placeholder="Your email" '
        'autocomplete="email" required>\n'
        '        <label for="ef-message-%s">What do you need help with?</label>\n'
        '        <textarea id="ef-message-%s" name="message" rows="3" '
        'placeholder="We want more calls from Google…" required></textarea>\n'
        '        <button class="btn btn-solid" type="submit">Get my free consultation</button>\n'
        '        <p class="form-note" role="status">Thanks — your message is in. '
        'We\'ll reply within one business day.</p>\n'
        '      </form>\n'
        '    </div>'
    ) % (form_name, form_name, htmlmod.escape(source, quote=True),
         form_name, form_name, form_name, form_name, form_name, form_name)
    html = html.replace('<section class="cta-band">',
                        '<section class="cta-band has-form">', 1)
    html, n = re.subn(
        r'<h2 class="reveal"><!-- cms:s:site\.cta_title -->.*?</h2>\s*'
        r'<a class="btn btn-outline-w reveal" href="/contact/">'
        r'<!-- cms:s:site\.cta_button -->.*?</a>',
        lambda m: section, html, count=1, flags=re.S)
    if not n:
        print('  WARNING: CTA band anchor not found; embedded form left out')
    return html


def render_contact_source(html):
    """Contact page form: hidden source field like embedded forms
    (Vishesh Dec 15) so submission email shows Contact Us page source."""
    if 'name="source" value="Contact Us page"' not in html:
        html = html.replace(
            '<input type="hidden" name="form-name" value="contact">',
            '<input type="hidden" name="form-name" value="contact">\n'
            '        <input type="hidden" name="source" value="Contact Us page">',1)
    # Automatic attribution fields (Vishesh Dec 15), filled by script.js
    # at submit: device, page URL, referrer, UTMs, local time, language,
    # and landing page (first page seen on this site this session).
    anchor = ('<input type="hidden" name="device" value="">'
              if 'name="device"' in html else
              '<input type="hidden" name="source" value="Contact Us page">')
    for field in ('device', 'page_url', 'referrer', 'utm_parameters',
                  'submitted_time', 'language',
                  'landing_page_first_page_seen'):
        if 'name="%s"' % field not in html:
            html = html.replace(
                anchor,
                anchor + '\n        <input type="hidden" name="%s" value="">' % field, 1)
            anchor = '<input type="hidden" name="%s" value="">' % field
    return html


def build_page(rel, content_path, sdata, posts):
    html_path = os.path.join(ROOT, rel)
    if not os.path.exists(html_path):
        return
    page_data = load_yaml_file(os.path.join(ROOT, content_path))
    html = open(html_path, encoding='utf-8').read()
    html = inject_chrome(html, sdata, posts)
    html = apply_markers(html, page_data, sdata, posts)
    html = regenerate_tool_faqs(html, PAGE_KIND[rel], page_data)
    html = render_home_faqs(html, PAGE_KIND[rel], page_data)
    html = render_services_faqs(html, PAGE_KIND[rel], page_data)
    html = render_tool_qa(html, PAGE_KIND[rel], page_data)
    html = render_other_tools(html, PAGE_KIND[rel], rel)
    html = render_tool_rating(html, PAGE_KIND[rel], rel)
    html = render_tool_cta(html, PAGE_KIND[rel], page_data)
    if PAGE_KIND[rel] == 'home':
        html = render_embedded_form(html, 'contact-home', 'Homepage')
    if PAGE_KIND[rel] == 'contact':
        html = render_contact_source(html)
    html = apply_meta(html, page_data)
    html = apply_schema(html, PAGE_KIND[rel], page_data, sdata,
                        {'path': _url_path(rel), 'posts': posts})
    html = apply_head_tags(html, _url_path(rel), page_data,
                           og_image=page_data.get('og_image') or page_data.get('hero_image'), og_type='website')
    open(html_path, 'w', encoding='utf-8').write(add_perf_hints(add_srcset(add_img_dims(add_lazy(html)))))
    print('built %s' % rel)

def add_perf_hints(html):
    """LCP hints (Dec 15, 2026 PageSpeed): hero/post-hero images and the
    first client logo (homepage LCP candidate) get fetchpriority=high and
    stay eager; heading font (700) preloaded alongside body 500. Idempotent."""
    if 'figtree-700.woff2" as="font"' not in html and 'figtree-500.woff2' in html:
        html = html.replace(
            '<link rel="preload" href="/assets/fonts/figtree-500.woff2" as="font" type="font/woff2" crossorigin>',
            '<link rel="preload" href="/assets/fonts/figtree-500.woff2" as="font" type="font/woff2" crossorigin>\n'
            '<link rel="preload" href="/assets/fonts/figtree-700.woff2" as="font" type="font/woff2" crossorigin>', 1)
    def hero_one(m):
        tag = m.group(0)
        if 'fetchpriority=' in tag or '{{' in tag:
            return tag
        return tag[:-1] + ' fetchpriority="high" loading="eager">'
    html = re.sub(r'<img[^>]+class="(?:hero-bg|post-hero-img)"[^>]*>', hero_one, html)
    # first client logo only (homepage marquee LCP candidate)
    m = re.search(r'<img src="/assets/clients/[^"]+"[^>]*>', html)
    if m and 'fetchpriority=' not in m.group(0):
        html = html[:m.start()] + m.group(0)[:-1] + ' fetchpriority="high" loading="eager">' + html[m.end():]
    return html


_IMG_DIM_CACHE = {}
def add_lazy(html):
    """Below-fold images load lazily (hero, header logo and client logos stay eager)."""
    def one(m):
        tag = m.group(0)
        # CMS <template> tags ({{...}} placeholders) must never be touched:
        # add_lazy once re-added loading="lazy" to the client-logo template,
        # which would have reintroduced the blurred-logo bug for new logos.
        if 'loading=' in tag or '{{' in tag or 'hero-bg' in tag or '/clients/' in tag or 'logo' in tag:
            return tag
        return tag[:-1] + ' loading="lazy" decoding="async">'
    return re.sub(r'<img[^>]+>', one, html)


def add_img_dims(html):
    """Inject width/height into <img> tags that lack them (CLS prevention),
    using each local raster image's natural size."""
    def one(m):
        tag = m.group(0)
        if 'width=' in tag or 'height=' in tag:
            return tag
        sm = re.search(r'src="([^"]+)"', tag)
        if not sm:
            return tag
        src = sm.group(1)
        if not src.startswith('/assets/') or src.lower().endswith('.svg'):
            return tag
        if src not in _IMG_DIM_CACHE:
            dims = None
            try:
                from PIL import Image
                with Image.open(os.path.join(ROOT, src.lstrip('/'))) as im:
                    dims = im.size
            except Exception:
                dims = None
            _IMG_DIM_CACHE[src] = dims
        dims = _IMG_DIM_CACHE[src]
        if not dims:
            return tag
        return tag[:-1] + ' width="%d" height="%d">' % dims
    return re.sub(r'<img [^>]*>', one, html)

_SRCSET_CACHE = {}
def add_srcset(html):
    """Add responsive srcset to local images that have a smaller variant
    on disk (e.g. foo-800.webp next to foo.webp), so phones download the
    smaller file instead of the desktop-sized one."""
    def one(m):
        tag = m.group(0)
        if 'srcset=' in tag or '/clients/' in tag:
            return tag
        sm = re.search(r'src="([^"]+)"', tag)
        if not sm:
            return tag
        src = sm.group(1)
        if not src.startswith('/assets/img/') or src.lower().endswith('.svg'):
            return tag
        stem, _, ext = src.rpartition('.')
        cands = []
        for w in (800, 1000, 1200):
            variant = '%s-%d.webp' % (stem, w)
            if variant not in _SRCSET_CACHE:
                _SRCSET_CACHE[variant] = os.path.exists(os.path.join(ROOT, variant.lstrip('/')))
            if _SRCSET_CACHE[variant]:
                cands.append((w, variant))
        if not cands:
            return tag
        if src not in _SRCSET_CACHE:
            try:
                from PIL import Image
                with Image.open(os.path.join(ROOT, src.lstrip('/'))) as im:
                    _SRCSET_CACHE[src] = im.size[0]
            except Exception:
                _SRCSET_CACHE[src] = None
        orig_w = _SRCSET_CACHE[src]
        if not orig_w:
            return tag
        parts = ['%s %dw' % (v, w) for w, v in cands]
        parts.append('%s %dw' % (src, orig_w))
        sizes = '(max-width: 720px) 100vw, 1920px' if 'hero' in src else '(max-width: 720px) 92vw, 800px'
        return tag[:-1] + ' srcset="%s" sizes="%s">' % (', '.join(parts), sizes)
    return re.sub(r'<img [^>]*>', one, html)

def render_sidebar_cta_title(html, fm):
    """Keep the sidebar CTA heading in sync with frontmatter.

    A missing/empty sidebar_cta_title removes the whole heading element
    (no empty heading gap above the CTA text/button); a title added back
    later re-inserts it before the CTA text. Idempotent either way.
    """
    pattern = (r'[ \t]*<h2 class="sidebar-h">'
               r'<!-- cms:s:sidebar_cta_title -->.*?<!-- /cms --></h2>\n?')
    title = str(fm.get('sidebar_cta_title') or '').strip()
    if not title:
        return re.sub(pattern, '', html, count=1, flags=re.S)
    if re.search(pattern, html, flags=re.S):
        return html  # apply_markers already refreshed the text
    heading = ('        <h2 class="sidebar-h"><!-- cms:s:sidebar_cta_title -->'
               + htmlmod.escape(title, quote=False) + '<!-- /cms --></h2>\n')
    return re.sub(r'([ \t]*<p class="cta-strong">)',
                  lambda m: heading + m.group(1), html, count=1)


def build_service(md_path, sdata, posts):
    fm, body = load_service_md(md_path)
    slug = os.path.splitext(os.path.basename(md_path))[0]
    html_path = os.path.join(ROOT, 'services', slug, 'index.html')
    if not os.path.exists(html_path):
        return
    page_data = dict(fm)
    page_data['__body__'] = body
    html = open(html_path, encoding='utf-8').read()
    html = inject_chrome(html, sdata, posts)
    html = apply_markers(html, page_data, sdata, posts)
    html = render_sidebar_cta_title(html, fm)
    # Summary Box (reminder 55): strip any previous copy, then insert the
    # current frontmatter version at the top of the detail content,
    # directly below the hero/H1.
    html = re.sub(r'<aside class="summary-box".*?</aside>', '', html, flags=re.S)
    summary_html = render_summary_box(fm)
    if summary_html and '<div class="detail-content">' in html:
        html = html.replace('<div class="detail-content">',
                            '<div class="detail-content">\n' + summary_html, 1)
    html = re.sub(r'<div class="faq-sec">.*?</details>\s*</div>', '', html, flags=re.S)
    faqs = [f for f in (fm.get('faqs') or [])
            if isinstance(f, dict) and f.get('q') and f.get('a')]
    if faqs:
        items = ''.join(
            '<details class="faq-item"><summary>%s</summary><p>%s</p></details>'
            % (htmlmod.escape(str(f['q'])), htmlmod.escape(str(f['a'])))
            for f in faqs)
        section = ('<div class="faq-sec"><div class="label reveal">FAQs</div><h2>Frequently Asked Questions</h2>'
                   + items + '</div>')
        anchor = html.find('cms:m:body')
        close = html.find('<!-- /cms -->', anchor)
        if anchor != -1 and close != -1:
            end = close + len('<!-- /cms -->')
            html = html[:end] + section + html[end:]
    html = render_service_tools(html, slug)
    html = render_embedded_form(
        html, 'contact-service',
        'Service page: %s' % (fm.get('title') or slug))
    html = apply_meta(html, fm)
    html = apply_schema(html, 'service', page_data, sdata,
                        {'path': '/services/%s/' % slug})
    html = apply_head_tags(html, '/services/%s/' % slug, fm,
                           og_image=fm.get('image'), og_type='website')
    open(html_path, 'w', encoding='utf-8').write(add_perf_hints(add_srcset(add_img_dims(add_lazy(html)))))
    print('built services/%s/' % slug)

def main():
    if not yaml:
        print('pyyaml not available; CMS content cannot be applied')
        return
    sdata = site_data()
    posts = [parse_post(p) for p in glob.glob(os.path.join(ROOT, 'content', 'blog', '*.md'))]
    posts.sort(key=lambda f: (f['date_obj'], f['slug']), reverse=False)
    posts.sort(key=lambda f: f['date_obj'], reverse=True)  # stable: date desc, slug asc on ties

    for rel, content_path in PAGE_MAP.items():
        build_page(rel, content_path, sdata, posts)

    for md_path in glob.glob(os.path.join(ROOT, 'content', 'services', '*.md')):
        build_service(md_path, sdata, posts)

    for fm in posts:
        d = os.path.join(ROOT, 'blog', fm['slug'])
        os.makedirs(d, exist_ok=True)
        html = apply_markers(inject_chrome(render_post(fm), sdata, posts), dict(fm), sdata, posts)
        html = apply_schema(html, 'post', dict(fm), sdata,
                            {'path': '/blog/%s/' % fm['slug'], 'fm': fm})
        html = apply_head_tags(html, '/blog/%s/' % fm['slug'], dict(fm),
                               og_image=fm.get('image'), og_type='article')
        open(os.path.join(d, 'index.html'), 'w', encoding='utf-8').write(add_perf_hints(add_srcset(add_img_dims(add_lazy(html)))))
        print('wrote blog/%s/index.html' % fm['slug'])

    blog_data = load_yaml_file(os.path.join(ROOT, 'content', 'pages', 'blog.yml'))
    home_data = load_yaml_file(os.path.join(ROOT, 'content', 'pages', 'home.yml'))
    html = apply_markers(inject_chrome(render_index(posts), sdata, posts), blog_data, sdata, posts)
    html = render_blog_faqs(html, blog_data)
    html = apply_meta(html, blog_data)
    html = apply_schema(html, 'blog', blog_data, sdata,
                        {'path': '/blog/', 'posts': posts})
    html = apply_head_tags(html, '/blog/', blog_data,
                           og_image=home_data.get('hero_image'), og_type='website')
    open(os.path.join(ROOT, 'blog', 'index.html'), 'w', encoding='utf-8').write(add_perf_hints(add_srcset(add_img_dims(add_lazy(html)))))
    print('wrote blog/index.html (%d posts)' % len(posts))

    build_sitemap(posts)
    build_llms_txt(posts)
    build_assets()

if __name__ == '__main__':
    main()
