#!/usr/bin/env python3
"""Freedom Works site checks. Run after every build, before anything goes live.

    python3 build.py
    python3 qa.py            # checks the built site in site/
    python3 qa.py --staging  # for a STAGING=1 build, where noindex is expected

Errors stop the release (exit code 1). Warnings are worth a look but don't block.
Standard library only, so it runs anywhere Python 3.11 runs.
"""
import os
import re
import sys
from html.parser import HTMLParser
from urllib.parse import urlparse, unquote

ROOT = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(ROOT, 'site')
DOMAIN = 'https://freedom.works'
STAGING = '--staging' in sys.argv
NOT_INDEXED = {'/404.html', '/404/'}          # pages that should carry noindex and stay out of the sitemap
EXTERNAL_HOSTS = ('freedom.works', 'www.freedom.works')


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.h1 = 0
        self.title = None
        self._in_title = False
        self.description = None
        self.canonical = None
        self.noindex = False
        self.links = []        # (tag, attr, value)
        self.missing_alt = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'h1':
            self.h1 += 1
        elif tag == 'title' and self.title is None:
            self._in_title = True
            self.title = ''
        elif tag == 'meta':
            name = (a.get('name') or '').lower()
            if name == 'description':
                self.description = a.get('content') or ''
            if name == 'robots' and 'noindex' in (a.get('content') or '').lower():
                self.noindex = True
        elif tag == 'link':
            rel = (a.get('rel') or '').lower().split()
            if 'canonical' in rel:
                self.canonical = a.get('href')
            elif 'stylesheet' in rel or 'icon' in rel or 'apple-touch-icon' in rel:
                self.links.append((tag, 'href', a.get('href') or ''))
        elif tag == 'img':
            if 'alt' not in a:
                self.missing_alt.append(a.get('src') or '(no src)')
            self.links.append((tag, 'src', a.get('src') or ''))
        elif tag == 'a' and a.get('href'):
            self.links.append((tag, 'href', a['href']))
        elif tag in ('script', 'source', 'video') and a.get('src'):
            self.links.append((tag, 'src', a['src']))

    def handle_endtag(self, tag):
        if tag == 'title':
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data


def url_for(path):
    rel = os.path.relpath(path, SITE).replace(os.sep, '/')
    if rel == 'index.html':
        return '/'
    if rel.endswith('/index.html'):
        return '/' + rel[:-len('index.html')]
    return '/' + rel


def load_redirects():
    rules = []
    p = os.path.join(SITE, '_redirects')
    if os.path.exists(p):
        for line in open(p, encoding='utf-8'):
            line = line.strip()
            if line and not line.startswith('#'):
                src = line.split()[0]
                if src.startswith('/'):
                    rules.append(src)
    return rules


def resolves(target, redirects):
    """True if an internal address maps to a file in site/ or to a redirect rule."""
    path = unquote(target)
    for src in redirects:
        if src.endswith('*') and path.startswith(src[:-1]):
            return True
        if path.rstrip('/') == src.rstrip('/'):
            return True
    local = os.path.join(SITE, path.lstrip('/'))
    if os.path.isfile(local):
        return True
    if os.path.isfile(os.path.join(local, 'index.html')):
        return True
    return False


def main():
    if not os.path.isdir(SITE):
        sys.exit('No site/ folder. Run python3 build.py first.')
    errors, warnings = [], []
    redirects = load_redirects()
    pages = {}
    for dirpath, _, files in os.walk(SITE):
        if os.path.join(SITE, 'assets') in dirpath:
            continue
        for f in files:
            if f.endswith('.html'):
                full = os.path.join(dirpath, f)
                p = Page()
                p.feed(open(full, encoding='utf-8').read())
                pages[url_for(full)] = p

    titles, descs = {}, {}
    broken = {}
    for url, p in sorted(pages.items()):
        exempt = url in NOT_INDEXED
        if p.h1 != 1:
            errors.append(f'{url}: {p.h1} H1 headings (needs exactly one)')
        if not (p.title or '').strip():
            errors.append(f'{url}: no <title>')
        else:
            titles.setdefault(p.title.strip(), []).append(url)
            if len(p.title.strip()) > 65:
                warnings.append(f'{url}: title is {len(p.title.strip())} characters, may be cut in Google ("{p.title.strip()}")')
        if not exempt:
            if not (p.description or '').strip():
                errors.append(f'{url}: no meta description')
            else:
                descs.setdefault(p.description.strip(), []).append(url)
                if len(p.description) > 165:
                    warnings.append(f'{url}: description is {len(p.description)} characters, may be cut in Google')
            if not p.canonical:
                errors.append(f'{url}: no canonical link')
            elif p.canonical != DOMAIN + url:
                warnings.append(f'{url}: canonical points to {p.canonical}')
            if p.noindex and not STAGING:
                errors.append(f'{url}: page is set to noindex (hidden from Google)')
        for src in p.missing_alt:
            errors.append(f'{url}: image with no alt text: {src}')
        for tag, attr, value in p.links:
            u = urlparse(value)
            if u.scheme in ('mailto', 'tel', 'javascript', 'data') or value.startswith('#'):
                continue
            if u.scheme in ('http', 'https'):
                if u.netloc not in EXTERNAL_HOSTS:
                    continue
                target = u.path or '/'
            else:
                if not u.path:
                    continue
                base = url if url.endswith('/') else url.rsplit('/', 1)[0] + '/'
                target = os.path.normpath(os.path.join(base, u.path)).replace(os.sep, '/')
                if u.path.endswith('/') and not target.endswith('/'):
                    target += '/'
            if not resolves(target, redirects):
                broken.setdefault(target, []).append(url)

    for target, where in sorted(broken.items()):
        more = f' and {len(where) - 1} more' if len(where) > 1 else ''
        errors.append(f'Broken link to {target} (on {where[0]}{more})')
    for t, where in titles.items():
        if len(where) > 1:
            warnings.append(f'Same title on {len(where)} pages: "{t}" ({", ".join(where[:4])})')
    for d, where in descs.items():
        if len(where) > 1:
            warnings.append(f'Same description on {len(where)} pages: {", ".join(where[:4])}')

    sm = os.path.join(SITE, 'sitemap.xml')
    if not os.path.exists(sm):
        errors.append('No sitemap.xml')
    else:
        locs = re.findall(r'<loc>([^<]+)</loc>', open(sm, encoding='utf-8').read())
        listed = set()
        for loc in locs:
            path = urlparse(loc).path or '/'
            listed.add(path)
            if path not in pages:
                errors.append(f'Sitemap lists a page that does not exist: {loc}')
        for url, p in pages.items():
            if url not in listed and url not in NOT_INDEXED and not p.noindex:
                warnings.append(f'{url}: not in the sitemap')

    robots = os.path.join(SITE, 'robots.txt')
    if os.path.exists(robots):
        txt = open(robots, encoding='utf-8').read()
        if re.search(r'^Disallow:\s*/\s*$', txt, re.M) and not STAGING:
            errors.append('robots.txt blocks the whole site (Disallow: /). Is STAGING switched on in Netlify?')
    else:
        errors.append('No robots.txt')

    print(f'Checked {len(pages)} pages.')
    for w in warnings:
        print('  warning:', w)
    for e in errors:
        print('  ERROR:  ', e)
    if errors:
        print(f'\n{len(errors)} error(s). Fix these before the change goes live.')
        sys.exit(1)
    print(f'\nNo errors. {len(warnings)} warning(s).')


if __name__ == '__main__':
    main()
