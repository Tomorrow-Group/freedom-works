#!/usr/bin/env python3
"""Bring new Substack posts into the site's Thinking section.

Reads the Substack feed and saves each new post as src/thinking/<slug>.md,
in the same format as the articles already there. It adds any post dated on
or after LAUNCH that the site doesn't have yet, so a post published out of
order still comes in, while older posts left out at launch stay out. It never
changes or deletes an article.

A GitHub Action (.github/workflows/substack-import.yml) runs this every
morning, checks the site still builds, and saves the new files to GitHub,
which makes Netlify publish them. To run it by hand:

    pip install -r requirements.txt
    python3 import_substack.py
    python3 fetch_thinking_images.py
    python3 build.py && python3 qa.py

If Substack can't be reached it says so and stops without changing anything.
"""
import email.utils
import html
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

import requests
from markdownify import markdownify

ROOT = os.path.dirname(os.path.abspath(__file__))
ARTICLES = os.path.join(ROOT, 'src', 'thinking')
FEED = os.environ.get('SUBSTACK_FEED', 'https://freedomworkings.substack.com/feed')
HEADERS = {'User-Agent': 'Mozilla/5.0 (compatible; FreedomWorksSiteBuild/1.0)'}
NS = {'content': 'http://purl.org/rss/1.0/modules/content/', 'dc': 'http://purl.org/dc/elements/1.1/'}
PEOPLE = {'Jon Williams', 'Aimée Luther'}        # bylines kept as written; anything else becomes "Freedom Works"
LAUNCH = '2026-10-20'                             # newest article at the site's launch import
MIN_WORDS = 120                                   # shorter than this is usually a paywalled preview: skipped

# Topic, from words in the title and subtitle. First match wins; otherwise "Culture and advertising".
TOPICS = [
    ('ai-and-creativity', r'\b(ai|agentic|agents?|generative|genai|llms?|automation|machine)\b'),
    ('on-the-model', r'\b(agency model|agencies|holding compan\w*|billable|by the hour|pitch\w*|procurement|independents?)\b'),
    ('talent-and-work', r'\b(talent|freelanc\w*|remote|careers?|creatives|hiring|workforce)\b'),
    ('purpose', r'\b(purpose|sustainab\w*|charity|climate)\b'),
]

REMOVE = [  # Substack furniture that has no place on the site
    r'<div class="subscription-widget[\s\S]*?</form>\s*</div>\s*</div>',
    r'<p class="button-wrapper"[\s\S]*?</p>',
    r'<div class="captioned-button-wrap"[\s\S]*?</div>\s*</div>',
    r'<div class="(?:youtube|tweet|instagram|spotify|apple-podcast|vimeo)[^"]*"[\s\S]*?</div>\s*</div>',
    r'<iframe[\s\S]*?</iframe>', r'<script[\s\S]*?</script>', r'<style[\s\S]*?</style>', r'<form[\s\S]*?</form>',
]


def existing():
    slugs, newest = set(), ''
    for f in os.listdir(ARTICLES):
        if not f.endswith('.md'):
            continue
        slugs.add(f[:-3])
        head = open(os.path.join(ARTICLES, f), encoding='utf-8').read(2000)
        m = re.search(r'^slug: "?([^"\n]+)"?', head, re.M)
        if m:
            slugs.add(m.group(1))
        m = re.search(r'^date: "?(\d{4}-\d\d-\d\d)', head, re.M)
        if m and m.group(1) > newest:
            newest = m.group(1)
    return slugs, newest


def fetch_feed():
    if os.path.exists(FEED):
        return open(FEED, 'rb').read()
    r = requests.get(FEED, headers=HEADERS, timeout=30)
    r.raise_for_status()
    return r.content


def clean_html(html):
    for pattern in REMOVE:
        html = re.sub(pattern, '', html)
    # captions are set as small italic headings, the same as the imported archive
    html = re.sub(r'<figcaption[^>]*>([\s\S]*?)</figcaption>', r'<h6><strong><em>\1</em></strong></h6>', html)
    # Substack wraps each image in a link to the full-size file: keep the image, drop the link
    html = re.sub(r'<a[^>]*class="image-link[^"]*"[^>]*>([\s\S]*?)</a>', r'\1', html)
    html = re.sub(r'<source[^>]*>', '', html)
    return html


def to_markdown(html):
    md = markdownify(clean_html(html), heading_style='ATX', bullets='-', strip=['span', 'picture', 'figure', 'div', 'svg'])
    md = re.sub(r'\n{3,}', '\n\n', md).strip()
    return md + '\n'


def plain(text):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', text or ''))).strip()


def quote(s):
    return json.dumps(s, ensure_ascii=False)   # build.py reads each value as JSON


def topic(title, subtitle):
    text = f'{title} {subtitle}'.lower()
    for key, pattern in TOPICS:
        if re.search(pattern, text):
            return key
    return 'culture-and-ads'


def main():
    slugs, newest = existing()
    try:
        root = ET.fromstring(fetch_feed())
    except Exception as e:  # network, Substack down, or not a feed: leave the site as it is
        print(f'Could not read the Substack feed ({FEED}): {e}. Nothing changed.')
        return 0
    added = []
    items = list(root.iter('item'))
    if items:
        print(f'Substack feed: {len(items)} posts, newest "{plain(items[0].findtext("title"))}" ({plain(items[0].findtext("pubDate"))}).')
    for item in items:
        link = (item.findtext('link') or '').strip()
        m = re.search(r'/p/([a-z0-9-]+)', link)
        if not m:
            continue
        slug = m.group(1)
        if slug in slugs:
            continue
        try:
            date = email.utils.parsedate_to_datetime(item.findtext('pubDate')).strftime('%Y-%m-%d')
        except Exception:
            continue
        if date < LAUNCH:
            continue
        title = plain(item.findtext('title'))
        html = item.findtext('content:encoded', namespaces=NS) or ''
        body = to_markdown(html)
        if len(plain(html).split()) < MIN_WORDS:
            print(f'Skipped "{title}": too short, probably a paid-only post.')
            continue
        subtitle = plain(item.findtext('description'))
        if not subtitle:
            first = next((p for p in body.split('\n\n') if p and not p.startswith(('#', '!', '>'))), '')
            subtitle = plain(re.sub(r'[*_\[\]]|\(http[^)]*\)', '', first))[:155].rsplit(' ', 1)[0] + '…'
        creator = plain(item.findtext('dc:creator', namespaces=NS))
        author = creator if creator in PEOPLE else 'Freedom Works'
        front = '\n'.join([
            '---',
            f'title: {quote(title)}',
            f'description: {quote(subtitle)}',
            f'date: "{date}"',
            f'author: {quote(author)}',
            f'slug: "{slug}"',
            'category: "thinking"',
            f'tag: "{topic(title, subtitle)}"',
            f'originalUrl: "{link}"',
            'originalPublisher: "Freedom Works"',
            '---', '', ''])
        with open(os.path.join(ARTICLES, slug + '.md'), 'w', encoding='utf-8') as f:
            f.write(front + body)
        slugs.add(slug)
        added.append(f'{date}  {title}')
    if added:
        print(f'Added {len(added)} new post(s):')
        for a in added:
            print('  ' + a)
    else:
        print(f'No new posts since {newest or "the start"}.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
