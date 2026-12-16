// Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
import { CONTACT_EMAIL, COPYRIGHT, IP_NOTICE, OWNER_URL } from "../lib/brand";

export default function Copyright({ full = false }: { full?: boolean }) {
  return (
    <footer className="copyright">
      <img src="/brand/cale-mark.png" alt="" />
      <div>
        <b>{COPYRIGHT}</b>
        {full && <div>{IP_NOTICE} See the <a href="#home" onClick={(e) => { e.preventDefault(); document.getElementById("terms")?.scrollIntoView({ behavior: "smooth" }); }}>terms of use</a>.</div>}
        <div>
          <a href={OWNER_URL} target="_blank" rel="noopener">Ali Can Bakir</a>
          {" · "}<a href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</a>
          {" · "}Third-party software and publications are credited in the Guide.
        </div>
      </div>
    </footer>
  );
}
