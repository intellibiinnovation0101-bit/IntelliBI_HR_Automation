"""IntelliBI appearance (themes) -- ONE shared file, kept byte-identical in the Identity service and in SalesIntel,
OperationsIntel and HRIntel (a test in each application compares it with the Identity copy).

Classic Light is the page as it has always looked: nothing in this file changes it. The other looks (Warm Sand, Ocean Teal,
Forest Green, Royal Indigo, Rose Berry, Graphite, Premium Dark; System Default = Classic by day, Premium Dark when the
device is dark; 29-Dec-2026: six clearly different light colour families instead of Soft / Vibrant) only give new values to the
CSS colour names the pages already use, so no page needs any other change.  css() and script() are served by every
application at /ibi/theme.css and /ibi/theme.js; the pages load both from <head>.

The person's choice is kept in a cookie (first paint, works with the IntelliBI sign-in off) and, with the sign-in on,
in the central Identity service so it follows the person to every portal and device.
"""
from __future__ import annotations

import hashlib

from fastapi import APIRouter, Request
from fastapi.responses import Response

THEMES = ("classic", "sand", "ocean", "forest", "indigo", "rose", "graphite", "dark", "system")

_CSS = r"""html[data-theme=sand]{--bg:#f1ece3;--card:#fffdf9;--field:#fbf6ec;--ink:#33261a;--navy:#33261a;--navy-bg:#4a3523;--mut:#6b5b4b;--line:#dfd5c5;--tint:#f0e4d0;--blue:#a84d0c;--link:#934208;--sky:#e2c7a0;--okbg:#e1f0e3;--ok-fg:#256a2f;--errbg:#f8e0dc;--err-fg:#a82a1c;--amberbg:#f7e8c4;--amber-fg:#7a4d00;--amb:#7a4d00;--warnbg:#f6e6d8;--orange:#c4480c;--orange-fg:#a8400b;--teal-fg:#00647a;--purple-fg:#4a3a9c;--pink-fg:#b8164f;--kf-035fff:var(--link);--kf-0b8a5b:var(--ok-fg);--kf-c8104f:var(--err-fg);--kf-b86e00:var(--amber-fg);--kf-8a5a00:var(--amber-fg);--kf-f45e1e:var(--orange-fg);--kf-0085a6:var(--teal-fg);--kf-391387:var(--purple-fg);--kf-fa2378:var(--pink-fg)}
html[data-theme=ocean]{--bg:#e3f1f2;--card:#ffffff;--field:#f5fbfc;--ink:#0a2f38;--navy:#0a2f38;--navy-bg:#0a4652;--mut:#40636b;--line:#bddce0;--tint:#d2ebee;--blue:#0a7186;--link:#075c6e;--sky:#9fd3dc;--okbg:#d9f3e6;--ok-fg:#087a50;--errbg:#ffe3ee;--err-fg:#c40d52;--amberbg:#ffefc7;--amber-fg:#8a5200;--amb:#8a5200;--warnbg:#ffeadf;--orange:#c4480c;--orange-fg:#a8400b;--teal-fg:#00647a;--purple-fg:#4a3a9c;--pink-fg:#b8164f;--kf-035fff:var(--link);--kf-0b8a5b:var(--ok-fg);--kf-c8104f:var(--err-fg);--kf-b86e00:var(--amber-fg);--kf-8a5a00:var(--amber-fg);--kf-f45e1e:var(--orange-fg);--kf-0085a6:var(--teal-fg);--kf-391387:var(--purple-fg);--kf-fa2378:var(--pink-fg)}
html[data-theme=forest]{--bg:#e5f0e8;--card:#fdfffd;--field:#f6fbf7;--ink:#12301f;--navy:#12301f;--navy-bg:#17432c;--mut:#476452;--line:#c2dac9;--tint:#d4eadb;--blue:#1a7544;--link:#126138;--sky:#a6d3b4;--okbg:#d9f3e6;--ok-fg:#0b6e46;--errbg:#fbe3e3;--err-fg:#b3261e;--amberbg:#f6ebc6;--amber-fg:#7a4f00;--amb:#7a4f00;--warnbg:#fbeadb;--orange:#c4480c;--orange-fg:#a8400b;--teal-fg:#00647a;--purple-fg:#4a3a9c;--pink-fg:#b8164f;--kf-035fff:var(--link);--kf-0b8a5b:var(--ok-fg);--kf-c8104f:var(--err-fg);--kf-b86e00:var(--amber-fg);--kf-8a5a00:var(--amber-fg);--kf-f45e1e:var(--orange-fg);--kf-0085a6:var(--teal-fg);--kf-391387:var(--purple-fg);--kf-fa2378:var(--pink-fg)}
html[data-theme=indigo]{--bg:#ebeafa;--card:#ffffff;--field:#f7f6fe;--ink:#1d1747;--navy:#1d1747;--navy-bg:#2a2072;--mut:#575380;--line:#d2cff0;--tint:#e0ddf9;--blue:#5638cc;--link:#4629b0;--sky:#bdb4f0;--okbg:#d9f3e6;--ok-fg:#087a50;--errbg:#ffe3ee;--err-fg:#c40d52;--amberbg:#ffefc7;--amber-fg:#8a5200;--amb:#8a5200;--warnbg:#ffeadf;--orange:#c4480c;--orange-fg:#a8400b;--teal-fg:#00647a;--purple-fg:#4a3a9c;--pink-fg:#b8164f;--kf-035fff:var(--link);--kf-0b8a5b:var(--ok-fg);--kf-c8104f:var(--err-fg);--kf-b86e00:var(--amber-fg);--kf-8a5a00:var(--amber-fg);--kf-f45e1e:var(--orange-fg);--kf-0085a6:var(--teal-fg);--kf-391387:var(--purple-fg);--kf-fa2378:var(--pink-fg)}
html[data-theme=rose]{--bg:#f9e9ef;--card:#fffdfd;--field:#fdf5f8;--ink:#3d1024;--navy:#3d1024;--navy-bg:#6a1b3f;--mut:#775064;--line:#ebc9d6;--tint:#f6dae4;--blue:#bb1555;--link:#9c1048;--sky:#eab0c8;--okbg:#dff3e8;--ok-fg:#0b6e46;--errbg:#fde1e1;--err-fg:#a82a1c;--amberbg:#fbefcc;--amber-fg:#7a4d00;--amb:#7a4d00;--warnbg:#fde8dc;--orange:#c4480c;--orange-fg:#a8400b;--teal-fg:#00647a;--purple-fg:#4a3a9c;--pink-fg:#b8164f;--kf-035fff:var(--link);--kf-0b8a5b:var(--ok-fg);--kf-c8104f:var(--err-fg);--kf-b86e00:var(--amber-fg);--kf-8a5a00:var(--amber-fg);--kf-f45e1e:var(--orange-fg);--kf-0085a6:var(--teal-fg);--kf-391387:var(--purple-fg);--kf-fa2378:var(--pink-fg)}
html[data-theme=graphite]{--bg:#e8eaed;--card:#ffffff;--field:#f7f8fa;--ink:#1f262e;--navy:#1f262e;--navy-bg:#2b333d;--mut:#525d69;--line:#cfd4da;--tint:#e0e4e9;--blue:#3a5a85;--link:#2f4d75;--sky:#b3bfce;--okbg:#dff2e7;--ok-fg:#146c43;--errbg:#fbe4e4;--err-fg:#b3261e;--amberbg:#f7ecca;--amber-fg:#7a4d00;--amb:#7a4d00;--warnbg:#f6e9df;--orange:#c4480c;--orange-fg:#a8400b;--teal-fg:#00647a;--purple-fg:#4a3a9c;--pink-fg:#b8164f;--kf-035fff:var(--link);--kf-0b8a5b:var(--ok-fg);--kf-c8104f:var(--err-fg);--kf-b86e00:var(--amber-fg);--kf-8a5a00:var(--amber-fg);--kf-f45e1e:var(--orange-fg);--kf-0085a6:var(--teal-fg);--kf-391387:var(--purple-fg);--kf-fa2378:var(--pink-fg)}
html[data-theme=sand] #br-ov,html[data-theme=ocean] #br-ov,html[data-theme=forest] #br-ov,html[data-theme=indigo] #br-ov,html[data-theme=rose] #br-ov,html[data-theme=graphite] #br-ov,html[data-theme=dark] #br-ov{--br-blue:var(--blue);--br-ink:var(--ink);--br-mut:var(--mut);--br-line:var(--line);--br-card:var(--card);--br-card2:var(--field);--br-soft:var(--tint)}
html[data-theme=dark]{color-scheme:dark;--bg:#0b1526;--card:#12213a;--field:#0f1c32;--ink:#e8eef9;--navy:#e8eef9;--navy-bg:#0b2447;--mut:#a3b3cf;--line:#26385a;--tint:#172b4d;--blue:#2f6df2;--link:#79adff;--sky:#2c4a7c;--okbg:#10352a;--ok-fg:#42d79b;--errbg:#3d1829;--err-fg:#ff7a9c;--amberbg:#3b2f12;--amber-fg:#f2b84b;--amb:#f2b84b;--warnbg:#3a2216;--orange:#c9430c;--orange-fg:#ff9a5c;--teal-fg:#3cc4dd;--purple-fg:#bdb0ff;--pink-fg:#ff7fb0;--grey:#6b7c99;--si-line:#26385a;--si-field:#34496e;--si-panel:#0f1c32;--si-mut:#a3b3cf;--si-lb:#79adff;--br-card:#12213a;--br-card2:#0f1c32;--br-soft:#172b4d;--br-ink:#e8eef9;--br-mut:#a3b3cf;--br-line:#26385a;--br-blue:#2f6df2;--kb-2a7bff:#1f427a;--kb-4a91e3:#224977;--kb-7a4fd1:#412b6e;--kb-7a5af5:#321f7a;--kb-7a74f6:#231f7a;--kb-8aa0bd:#3d4a5c;--kb-a5d6a7:#376239;--kb-a9d08e:#486435;--kb-b4b4b4:#4c4c4c;--kb-b4d0ff:#1e3f77;--kb-c9d0db:#414a58;--kb-ccfbf1:#1a6958;--kb-d6deec:#313f56;--kb-dbe8ff:#17305b;--kb-dcedc8:#4c662e;--kb-dcf8c6:#416e1d;--kb-dfe4ec:#343d4c;--kb-e0f4f8:#1e4c55;--kb-e2f5ec:#25503b;--kb-e3efff:#153155;--kb-e3f5ec:#254e3a;--kb-e5484d:#782124;--kb-e5f4e4:#2a4c28;--kb-e6ebf4:#28344a;--kb-e6eefb:#192f53;--kb-e6efff:#152b53;--kb-e6f5f9:#1e4550;--kb-e6f6ee:#244c38;--kb-e6f6fa:#1b4751;--kb-e7edf6:#25344b;--kb-e7efe9:#324436;--kb-e7f6ee:#254b36;--kb-e7f6ef:#254b39;--kb-e8edf5:#273448;--kb-e8f0ff:#142a52;--kb-e8f7ef:#234b35;--kb-e8f7f0:#234b38;--kb-e9eef6:#263348;--kb-e9f6fa:#1c424e;--kb-e9f8f1:#214b37;--kb-eaf1ff:#142850;--kb-eaf6f0:#264736;--kb-eaf8f0:#214933;--kb-eceff4:#2b3441;--kb-ecf3ff:#142a4f;--kb-ecf8f2:#224734;--kb-edf1f7:#253144;--kb-edf3ff:#14274e;--kb-eef0f4:#2d333e;--kb-eef1f5:#2b333f;--kb-eef1f6:#283141;--kb-eef2f7:#263242;--kb-eef2f8:#233044;--kb-eef3ff:#13244e;--kb-eef7e4:#3a5022;--kb-eef9fb:#1b424a;--kb-eefaf3:#1e472f;--kb-eefaf4:#1e4733;--kb-ef9a9a:#762323;--kb-efe9fb:#2b1950;--kb-efeafd:#251452;--kb-efeaff:#221450;--kb-efedf8:#292345;--kb-effaf5:#1f4634;--kb-effaf7:#1f463b;--kb-f0b44c:#7a591f;--kb-f0f5ff:#13264c;--kb-f0f6ff:#132a4c;--kb-f0fbf6:#1c4733;--kb-f1ecfb:#2b1a4c;--kb-f1f3f6:#2b313b;--kb-f1f3f8:#262d3f;--kb-f1f4f9:#232e41;--kb-f1f4fa:#202c43;--kb-f1f5f9:#233241;--kb-f1f5fc:#192a48;--kb-f1faf5:#20432f;--kb-f2f3f5:#2e3138;--kb-f2f6fd:#15284a;--kb-f3edff:#27144e;--kb-f3eefc:#2a184c;--kb-f3eefe:#26144e;--kb-f3f0fa:#2a1f44;--kb-f3f6fa:#212e3f;--kb-f3f6fb:#1e2c42;--kb-f3f7fc:#1a2d45;--kb-f3f7ff:#12254a;--kb-f3f8ff:#122a4a;--kb-f4f0fc:#291849;--kb-f4f6fa:#232b3d;--kb-f4f7fc:#1b2a43;--kb-f4f8ff:#122649;--kb-f4fbf6:#1f4028;--kb-f4fbf7:#1f402d;--kb-f5f6f8:#2a2e37;--kb-f5f8fc:#1c2c41;--kb-f5f8fd:#172845;--kb-f5f8fe:#122549;--kb-f5f9ff:#122848;--kb-f6f8fb:#212c3c;--kb-f6f8fc:#1d2840;--kb-f6f9ff:#122448;--kb-f7f2ff:#28134b;--kb-f7f8fa:#272c37;--kb-f7f9fc:#1e2b3d;--kb-f7f9fd:#192742;--kb-f7faff:#122647;--kb-f7fbf8:#233a28;--kb-f8fafc:#202d3b;--kb-f8fafd:#1a2940;--kb-f8faff:#122146;--kb-f8fbff:#122846;--kb-fa2378:#7a1f43;--kb-fafbfd:#1e273a;--kb-fafcff:#112645;--kb-fbfcfe:#18253e;--kb-fde4d8:#5f2f18;--kb-fdeaea:#521414;--kb-fdeaee:#521421;--kb-fdecea:#521b14;--kb-fdecec:#501414;--kb-fdeef2:#4f1424;--kb-fdf2dc:#5c4517;--kb-ffa347:#7a4c1f;--kb-ffcc80:#7a561f;--kb-ffd1d1:#621919;--kb-ffd966:#7a641f;--kb-ffe3ec:#55152a;--kb-ffe9dd:#5a2e16;--kb-ffeadf:#582d16;--kb-fff0e0:#583816;--kb-fff0e8:#522a14;--kb-fff0f5:#4c1326;--kb-fff0f6:#4c132a;--kb-fff1a8:#7a6c1f;--kb-fff1d6:#5f4718;--kb-fff1e6:#533015;--kb-fff1e8:#522c14;--kb-fff1e9:#512a14;--kb-fff1f3:#4b131b;--kb-fff2c2:#6d5c1b;--kb-fff2ea:#502b14;--kb-fff3c4:#6c5b1b;--kb-fff3cd:#655319;--kb-fff3ec:#4f2a14;--kb-fff4c2:#6d5e1b;--kb-fff4e0:#584016;--kb-fff59d:#7a711f;--kb-fff6f1:#4b2713;--kb-fff7e6:#533f15;--kb-fff7f1:#4b2b13;--kb-fff8d6:#5f5318;--kb-fff8e6:#534215;--kb-fff8ec:#4f3914;--kb-fff8f3:#4a2a12;--kb-fffaf6:#482a12;--kb-fffdf5:#483e12;--kf-00657e:#98e4f7;--kf-0085a6:var(--teal-fg);--kf-0249c4:#7da9f4;--kf-02d2fe:#68daf3;--kf-035fff:var(--link);--kf-097349:#99f7d1;--kf-0a5f40:#a2f5d7;--kf-0b6b46:#9df5d3;--kf-0b6b47:#9df5d4;--kf-0b6e99:#8ad5f5;--kf-0b7a4b:#96f6cd;--kf-0b7a4f:#96f6d1;--kf-0b8a5b:var(--ok-fg);--kf-0d6a33:#9ef3c1;--kf-0f2138:#b8cfec;--kf-0f2a44:#b2d0ee;--kf-0f5e57:#a5f1ea;--kf-0f766e:#9af2eb;--kf-111111:#dadada;--kf-12823f:#95f0ba;--kf-16774a:#9cedc7;--kf-17324f:#b0cbe8;--kf-1a3d0c:#c5f0b3;--kf-1b355e:#aac1e7;--kf-1d4ed8:#7392ec;--kf-1e3a8a:#96abe8;--kf-1e9e5a:#8ce9b8;--kf-1f3a2f:#c0ddd1;--kf-25d366:#77e7a1;--kf-2b3c57:#b3c2da;--kf-2f5d4a:#b1d8c8;--kf-391387:var(--purple-fg);--kf-3c5075:#a8b7d2;--kf-3f7a25:#b4e29f;--kf-44627f:#a4bace;--kf-46556f:#adb8cb;--kf-475569:#b0bbca;--kf-4a2fa8:#9e8cdf;--kf-4a5a75:#abb6ca;--kf-4b5f80:#a5b3ca;--kf-4c5a72:#adb7c8;--kf-4d5563:#b5bbc5;--kf-4f7a12:#ccf099;--kf-5a3bbd:#9985d9;--kf-5a4300:#f8e3a5;--kf-5a4ca3:#9d94cd;--kf-5b2bb5:#a585e2;--kf-5b6b80:#a8b3c1;--kf-5c2208:#f7bca2;--kf-5d6b80:#a8b2c0;--kf-5f1410:#f0a8a5;--kf-6a2fd0:#a07ae1;--kf-6a3fd1:#9576de;--kf-6a7a95:#a0aabb;--kf-6b5200:#f7e39f;--kf-6b7a90:#a2acba;--kf-7a1020:#f298a6;--kf-7a1a1a:#ea9c9c;--kf-7a2a07:#f7b497;--kf-7a3a12:#f0ba99;--kf-7a5300:#f7d999;--kf-7a879c:#9ca6b5;--kf-8a0c37:#f58fb2;--kf-8a0c38:#f58fb3;--kf-8a5a00:var(--amber-fg);--kf-8a6d00:#f6e193;--kf-8a8f98:#a1a5ac;--kf-8a93a3:#99a1af;--kf-8d1b31:#ea93a4;--kf-9a3412:#f1a48b;--kf-9a5b00:#f6cb8d;--kf-a1142c:#f0889a;--kf-a35c00:#f6c78a;--kf-a50d41:#f585ab;--kf-b3124f:#f280ab;--kf-b3233f:#e78497;--kf-b3261e:#ea8983;--kf-b3410e:#f5a37f;--kf-b42318:#ee8981;--kf-b45309:#f5b380;--kf-b4570a:#f5b580;--kf-b5430f:#f4a37e;--kf-b6400d:#f5a27e;--kf-b8322e:#e08784;--kf-b86300:#f5c082;--kf-b86e00:var(--amber-fg);--kf-b9440f:#f4a27c;--kf-c0430b:#f4a17b;--kf-c2185b:#ef7ba9;--kf-c2410c:#f49e7a;--kf-c4440f:#f49d78;--kf-c62828:#e57d7d;--kf-c8104f:var(--err-fg);--kf-d81b6a:#ed72a6;--kf-d93025:#e77b74;--kf-e0561b:#ee956f;--kf-e0a100:#f4d074;--kf-f45e1e:var(--orange-fg);--kf-fa2378:var(--pink-fg);--kl-8fb6ff:#304b7e;--kl-99e6d8:#327b6e;--kl-9fd3e0:#386976;--kl-a9c3ee:#304d7e;--kl-b4d0ff:#2b4672;--kl-b6e9de:#357467;--kl-b7e4c9:#3b7150;--kl-b8c4d6:#465367;--kl-b9cffb:#2b4372;--kl-b9d1ff:#2a4270;--kl-bcd3ff:#2a416e;--kl-bfe3d2:#3d6b55;--kl-bfe6d1:#396c51;--kl-bfe6d3:#396c53;--kl-bfe6ee:#306671;--kl-bfe8d0:#376d4e;--kl-c5ccd6:#4b5460;--kl-c7d2fe:#28356a;--kl-c7d6fe:#283a6a;--kl-c9bfe0:#4c4069;--kl-c9d0db:#47515f;--kl-c9d2e3:#3f4b63;--kl-cddcf0:#2f4868;--kl-cfd6e2:#424c5d;--kl-cfd8e6:#3d4a5f;--kl-cfdcea:#384c62;--kl-cfe0ff:#273d66;--kl-d3e0f5:#284168;--kl-d3ece0:#36604c;--kl-d5dfee:#344560;--kl-d6deea:#3a475c;--kl-d8caf3:#412a6d;--kl-d9ccf5:#3e296c;--kl-d9cdfa:#392869;--kl-d9e6ff:#253a62;--kl-dbe3ec:#394858;--kl-ddd2f5:#3d2869;--kl-dfe5ee:#384456;--kl-dfe8f6:#2a3f5f;--kl-e3e6eb:#3e444f;--kl-e3ebf7:#293e5d;--kl-e58b85:#7e3530;--kl-e6d6ff:#3e2663;--kl-e6ebf3:#333f54;--kl-e8edf5:#303e54;--kl-edf1f6:#313f4f;--kl-edf1f7:#2f3c51;--kl-edf2fa:#263958;--kl-eef2f8:#2d3c52;--kl-f0b4b0:#7a332e;--kl-f0d9a8:#7e6530;--kl-f1d9a6:#7e6530;--kl-f3b8cb:#752d44;--kl-f3c2cd:#712b3b;--kl-f3dc9a:#7e6a30;--kl-f5c2d4:#702b43;--kl-f5d28a:#7e6430;--kl-f6b79b:#7e4830;--kl-f6c3d5:#6f2a43;--kl-f6c48f:#7e5830;--kl-f6c4d6:#6f2a43;--kl-f6c7a8:#7b4d2f;--kl-f7c9d2:#6c2936;--kl-f8d7c4:#6e432a;--kl-f9c3a8:#7a472e;--kl-fdc9a4:#7a4e2e;--kl-ffa347:#7e5730;--kl-ffd2bd:#6e3f2a}
.ibi-ap{display:flex;align-items:center;gap:10px;border-top:1px solid var(--line,#dfe6f1);margin:6px 0 0;padding:10px 12px 6px}
.ibi-ap .apl{margin-right:auto;font-size:10.5px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--mut,#5b6b86)}
.ibi-ap .dots{display:flex;gap:4px;align-items:center}
.ibi-ap .dot{width:17px;height:17px;border-radius:50%;cursor:pointer;flex:none;box-shadow:inset 0 0 0 1px rgba(7,35,74,.28);outline:0;border:2px solid transparent;background-clip:padding-box}
.ibi-ap .dot:hover,.ibi-ap .dot:focus-visible{border-color:var(--sky,#b4d0ff)}
.ibi-ap .dot[aria-checked=true]{border-color:var(--blue,#035fff)}
.ibi-ap .dot:focus-visible{outline:2px solid var(--blue,#035fff);outline-offset:2px}
.ibi-ap .rst{width:24px;height:24px;display:inline-flex;align-items:center;justify-content:center;border-radius:50%;cursor:pointer;color:var(--link,var(--blue,#035fff));outline:0}
.ibi-ap .rst:hover,.ibi-ap .rst:focus-visible{background:var(--tint,#eef4ff)}
.ibi-ap .rst:focus-visible{outline:2px solid var(--blue,#035fff);outline-offset:1px}
.ibi-ap .rst[aria-disabled=true]{opacity:.35;cursor:default;pointer-events:none}
html[data-theme=dark] .ibi-ap .dot{box-shadow:inset 0 0 0 1px rgba(255,255,255,.35)}
html[data-theme=dark] .brand>img,html[data-theme=dark] .lbox>img,html[data-theme=dark] .login img,html[data-theme=dark] img.lg{background:#fff;border-radius:8px;padding:2px 6px;box-sizing:content-box}"""

_JS = r"""/* IntelliBI appearance: first paint, the Appearance row in the account menu, and the saved choice (cookie + IntelliBI sign-in). */
(function () {
  if (window.__ibiTheme) return;
  var T = ['classic', 'sand', 'ocean', 'forest', 'indigo', 'rose', 'graphite', 'dark', 'system'], R = document.documentElement;
  var NAME = {classic: 'Classic Light', sand: 'Warm Sand', ocean: 'Ocean Teal', forest: 'Forest Green', indigo: 'Royal Indigo', rose: 'Rose Berry',
    graphite: 'Graphite', dark: 'Premium Dark', system: 'System Default'};
  var SW = {
    classic: 'linear-gradient(135deg,#0a3a7a 50%,#f2f5fa 50%)', sand: 'linear-gradient(135deg,#4a3523 50%,#f1ece3 50%)',
    ocean: 'linear-gradient(135deg,#0a4652 50%,#e3f1f2 50%)', forest: 'linear-gradient(135deg,#17432c 50%,#e5f0e8 50%)',
    indigo: 'linear-gradient(135deg,#2a2072 50%,#ebeafa 50%)', rose: 'linear-gradient(135deg,#6a1b3f 50%,#f9e9ef 50%)',
    graphite: 'linear-gradient(135deg,#2b333d 50%,#e8eaed 50%)', dark: 'linear-gradient(135deg,#0f3a73 50%,#0b1526 50%)',
    system: 'linear-gradient(135deg,#f2f5fa 50%,#0b1526 50%)'
  };
  var mq = window.matchMedia ? matchMedia('(prefers-color-scheme: dark)') : null;
  function ck() { var m = document.cookie.match(/(?:^|; )ibi_theme=([a-z]+)/); return m && T.indexOf(m[1]) >= 0 ? m[1] : 'classic'; }
  function wr(p) { document.cookie = 'ibi_theme=' + p + ';Path=/;Max-Age=31536000;SameSite=Lax' + (location.protocol === 'https:' ? ';Secure' : ''); }
  function res(p) { return p === 'system' ? (mq && mq.matches ? 'dark' : 'classic') : p; }
  var pref = ck();
  function apply(p, keep) { R.setAttribute('data-theme', res(p)); if (!keep) R.setAttribute('data-pref', p); }
  apply(pref);
  if (mq && mq.addEventListener) mq.addEventListener('change', function () { if (pref === 'system') apply('system'); });
  window.__ibiTheme = {get: function () { return pref; }, names: NAME};

  // ---- the saved choice (IntelliBI sign-in): the same person gets the same look in every portal and on every device
  var on = true, dirty = false;
  function api(method, body) {
    return fetch('/sso/theme', {method: method, cache: 'no-store', credentials: 'same-origin',
      headers: body ? {'Content-Type': 'application/json', 'X-IBI': '1'} : {}, body: body ? JSON.stringify(body) : undefined})
      .then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; });
  }
  function save(p) {
    if (!on) return;
    dirty = true;
    api('POST', {theme: p === 'classic' ? '' : p}).then(function (j) { if (j && j.ok) dirty = false; });
  }
  function pull() {
    if (!on || document.hidden) return;
    var c = ck();
    if (c !== pref) { pref = c; apply(pref); mark(); }                      // another tab or portal in this browser changed it
    api('GET').then(function (j) {
      if (!j || j.enabled === false) { if (j) on = false; return; }
      var s = T.indexOf(j.theme) >= 0 ? j.theme : 'classic';
      if (dirty) { save(pref); return; }
      if (s !== pref) { pref = s; wr(s); apply(s); mark(); }
    });
  }
  setTimeout(pull, 1200);
  setInterval(pull, 60000);
  document.addEventListener('visibilitychange', pull);

  // ---- the Appearance row, added every time the account menu is filled
  var RST = '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 12a9 9 0 1 0 3-6.7"/><path d="M3 4v5h5"/></svg>';
  function row() {
    var h = '<div class="ibi-ap" role="radiogroup" aria-label="Appearance"><span class="apl">Theme</span><span class="dots">';
    T.forEach(function (t) {
      h += '<span class="dot" role="radio" tabindex="' + (t === pref ? 0 : -1) + '" data-t="' + t + '" title="' + NAME[t] + '" aria-label="' + NAME[t] +
        '" aria-checked="' + (t === pref) + '" style="background:' + SW[t] + '"></span>';
    });
    return h + '</span><span class="rst" role="button" tabindex="0" title="Restore default (Classic Light)" aria-label="Restore default appearance"' +
      (pref === 'classic' ? ' aria-disabled="true"' : '') + '>' + RST + '</span></div>';
  }
  function mark() {
    var g = document.querySelector('.ibi-ap'); if (!g) return;
    [].forEach.call(g.querySelectorAll('.dot'), function (d) { var o = d.dataset.t === pref; d.setAttribute('aria-checked', o); d.tabIndex = o ? 0 : -1; });
    var r = g.querySelector('.rst'); if (r) { if (pref === 'classic') r.setAttribute('aria-disabled', 'true'); else r.removeAttribute('aria-disabled'); }
  }
  function choose(p) { pref = p; wr(p); apply(p); mark(); save(p); }
  function wire(m) {
    if (!m || m.querySelector('.ibi-ap')) return;
    if (!m.firstElementChild) return;                              // not filled yet
    m.insertAdjacentHTML('beforeend', row());
    var g = m.querySelector('.ibi-ap'), dots = g.querySelector('.dots');
    function pv(e) { var d = e.target.closest ? e.target.closest('.dot') : null; if (d) apply(d.dataset.t, true); }
    function back() { apply(pref); }
    dots.addEventListener('mouseover', pv); dots.addEventListener('focusin', pv);
    dots.addEventListener('mouseleave', back); dots.addEventListener('focusout', back);
    g.addEventListener('click', function (e) {
      var d = e.target.closest('.dot'), r = e.target.closest('.rst');
      if (d) choose(d.dataset.t); else if (r && pref !== 'classic') choose('classic');
      e.stopPropagation();
    });
    g.addEventListener('keydown', function (e) {
      var d = e.target.closest ? e.target.closest('.dot') : null, r = e.target.closest ? e.target.closest('.rst') : null;
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); if (d) choose(d.dataset.t); else if (r && pref !== 'classic') choose('classic'); return; }
      if (d && (e.key === 'ArrowRight' || e.key === 'ArrowLeft')) {
        e.preventDefault(); e.stopPropagation();
        var i = T.indexOf(d.dataset.t) + (e.key === 'ArrowRight' ? 1 : -1); i = (i + T.length) % T.length;
        var n = dots.children[i]; n.focus(); choose(T[i]);
      }
    });
  }
  function find() { return document.getElementById('whomenu') || document.querySelector('.whomenu'); }
  function watch() {
    var m = find();
    if (!m) return false;
    wire(m);
    new MutationObserver(function () { wire(m); }).observe(m, {childList: true});
    return true;
  }
  function boot() {
    if (watch()) return;
    var o = new MutationObserver(function () { if (watch()) o.disconnect(); });
    o.observe(document.body || R, {childList: true, subtree: true});
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
})();
"""


def css() -> str:
    return _CSS


def script() -> str:
    return _JS


def etag() -> str:
    return hashlib.sha1((_CSS + _JS).encode("utf-8")).hexdigest()[:16]


def assets_router():
    """The two files every page loads from <head>: /ibi/theme.css and /ibi/theme.js (an ETag, so a visit costs one 304)."""
    r = APIRouter()

    def asset(request: Request, body: str, media: str):
        tag = '"' + etag() + '"'
        if request.headers.get("if-none-match") == tag:
            return Response(status_code=304, headers={"ETag": tag, "Cache-Control": "no-cache"})
        return Response(body, media_type=media, headers={"ETag": tag, "Cache-Control": "no-cache"})

    @r.get("/ibi/theme.css")
    def theme_css(request: Request):
        return asset(request, css(), "text/css")

    @r.get("/ibi/theme.js")
    def theme_js(request: Request):
        return asset(request, script(), "application/javascript")

    return r


HEAD_TAGS = '<link rel="stylesheet" href="/ibi/theme.css"><script src="/ibi/theme.js"></script>'
