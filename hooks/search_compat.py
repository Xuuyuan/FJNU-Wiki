"""Temporary fix for Material 9.8.2's Chinese query segmentation boundaries.

The original algorithm is in Material's
src/templates/assets/javascripts/integrations/search/query/segment/index.ts.
Keep this compatibility patch narrow: an unknown worker must fail the build so
an upgrade cannot silently reintroduce truncated Chinese queries.
"""

# Embedded segment function: Copyright (c) 2016-2025 Martin Donath
# <martin.donath@squidfunk.com>, Material for MkDocs, MIT License.
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to
# deal in the Software without restriction, including without limitation the
# rights to use, copy, modify, merge, publish, distribute, sublicense, and/or
# sell copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NON-INFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING
# FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS
# IN THE SOFTWARE.

import hashlib
import re
from pathlib import Path

from mkdocs.exceptions import PluginError
from mkdocs.plugins import event_priority

# Exact audited minified function, excluding its minifier-assigned name.
ORIGINAL = (
    "(t,e){let r=new Set,n=new Uint16Array(t.length);"
    "for(let s=0;s<t.length;s++)for(let o=s+1;o<t.length;o++)"
    "t.slice(s,o)in e&&(n[s]=o-s);let i=[0];for(let s=i.length;s>0;){"
    "let o=i[--s];for(let u=1;u<n[o];u++)n[o+u]>n[o]-u&&"
    "(r.add(t.slice(o,o+u)),i[s++]=o+u);let a=o+n[o];"
    "n[a]&&a<t.length-1&&(i[s++]=a),r.add(t.slice(o,a))}"
    'return r.has("")?new Set([t]):r}'
)
FIXED = ORIGINAL.replace("o<t.length;o++", "o<=t.length;o++").replace(
    "a<t.length-1", "a<t.length"
)


def patch_worker(source):
    """Include the last character in dictionary matches and continuation."""
    if source.count(ORIGINAL) != 1:
        raise PluginError(
            "Unrecognized Material search worker. Install requirements.txt, "
            "or review hooks/search_compat.py before upgrading Material."
        )
    source = source.replace(ORIGINAL, FIXED)
    # The distributed map describes the unpatched worker.
    return re.sub(r"(?m)^//# sourceMappingURL=.*$", "", source)


@event_priority(-100)
def on_post_build(config):
    site = Path(config.site_dir)
    workers = list((site / "assets/javascripts/workers").glob("search.*.min.js"))
    # Ignore our output when rebuilding without cleaning the site.
    workers = [p for p in workers if not p.name.startswith("search.fjnu-")]
    if len(workers) != 1:
        raise PluginError("Expected one Material search worker to patch.")
    original = workers[0]
    patched = patch_worker(original.read_text(encoding="utf-8"))
    digest = hashlib.sha256(patched.encode("utf-8")).hexdigest()[:12]
    name = f"search.fjnu-{digest}.min.js"
    original.with_name(name).write_text(patched, encoding="utf-8")
    # Content-address the corrected worker so CDN/browser caches cannot retain
    # the old behavior. All pages (including nested pages) use this config URL.
    for page in site.rglob("*.html"):
        html = page.read_text(encoding="utf-8")
        if original.name in html:
            page.write_text(html.replace(original.name, name), encoding="utf-8")
