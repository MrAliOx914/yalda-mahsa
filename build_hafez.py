#!/usr/bin/env python3
"""Build a compact local Hafez ghazal database from Ganjoor's public data."""
import json, re, time, urllib.request, concurrent.futures, os
BASE = 'https://raw.githubusercontent.com/ganjoor/ganjoor-data/main'
HEADERS = {'User-Agent': 'YaldaMahsa-Hafez-Builder/1.0'}

def get_json(url, attempts=5):
    last = None
    for n in range(attempts):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.loads(r.read().decode('utf-8-sig'))
        except Exception as e:
            last = e
            time.sleep(min(2 ** n, 12))
    raise RuntimeError(f'Could not fetch {url}: {last}')

def clean(s):
    return re.sub(r'\s+', ' ', s or '').strip()

def main():
    cat = get_json(BASE + '/poets/hafez/ghazal/_cat.json')
    refs = cat.get('Poems') or []
    if not refs:
        raise RuntimeError('No ghazals found in Ganjoor category index')
    def one(ref):
        path = ref.get('FullUrl') or ref.get('Url') or ''
        if not re.fullmatch(r'/hafez/ghazal/sh\d+', path):
            return None
        poem = get_json(BASE + '/poets' + path + '.json')
        sections = poem.get('Sections') or []
        text = '\n\n'.join((s.get('PlainText') or '').strip() for s in sections if (s.get('PlainText') or '').strip())
        if not text:
            verses = poem.get('Verses') or []
            pairs, current, bits = [], None, []
            for v in verses:
                idx = v.get('CoupletIndex', v.get('VOrder'))
                if current is not None and idx != current:
                    if bits: pairs.append('    '.join(bits))
                    bits = []
                current = idx
                if v.get('Text'): bits.append(v['Text'].strip())
            if bits: pairs.append('    '.join(bits))
            text = '\n'.join(pairs)
        summaries = {}
        for v in poem.get('Verses') or []:
            summary = clean(v.get('CoupletSummary'))
            idx = v.get('CoupletIndex')
            if summary and idx is not None:
                summaries.setdefault(str(idx), summary)
        num = re.search(r'sh(\d+)$', path)
        return {
            'id': poem.get('Id', ref.get('Id')),
            'number': int(num.group(1)) if num else len(refs),
            'title': poem.get('Title') or ref.get('Title') or 'غزلی از حافظ',
            'text': text,
            'summary': clean(poem.get('PoemSummary')),
            'couplets': [summaries[k] for k in sorted(summaries, key=lambda x:int(x))]
        }
    poems=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        futures=[pool.submit(one, r) for r in refs]
        for i, f in enumerate(concurrent.futures.as_completed(futures), 1):
            item=f.result()
            if item and item['text']:
                poems.append(item)
            if i % 25 == 0:
                print(f'Processed {i}/{len(refs)}')
    poems.sort(key=lambda x:x['number'])
    if len(poems) < len(refs) * 0.9:
        raise RuntimeError(f'Only {len(poems)} of {len(refs)} ghazals were built; refusing incomplete output')
    output={'source':'Ganjoor public data','source_url':'https://github.com/ganjoor/ganjoor-data','generated_at':time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),'count':len(poems),'poems':poems}
    with open('hafez.json','w',encoding='utf-8') as f:
        json.dump(output,f,ensure_ascii=False,separators=(',',':'))
    size=os.path.getsize('hafez.json')
    print(f'Created hafez.json: {len(poems)} ghazals, {size:,} bytes ({size/1024/1024:.2f} MB)')
    if size >= 25*1024*1024:
        raise RuntimeError('hafez.json exceeds GitHub per-file upload limit')

if __name__ == '__main__': main()
