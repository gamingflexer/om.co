import { useEffect, useRef, useState } from "react";
import Seo from "../components/Seo";
import Journey, { PAGES } from "../components/Journey";
import SiteFooter from "../components/SiteFooter";
import JourneyNav from "../components/JourneyNav";
import HeroCopy from "../components/HeroCopy";

// Local Data
import data from "../data/portfolio.json";

const personJsonLd = {
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "Person",
      "@id": `${data.siteUrl}/#person`,
      name: data.name,
      url: `${data.siteUrl}/`,
      jobTitle: "Founder & CEO",
      description: data.siteDescription,
      worksFor: [
        { "@type": "Organization", name: "Ayu Health", url: "https://www.ayuapp.com/" },
        { "@type": "Organization", name: "FusionCyber", url: "https://www.fusioncyber.co/" },
      ],
      alumniOf: [
        { "@type": "CollegeOrUniversity", name: "Pillai College of Engineering" },
        { "@type": "CollegeOrUniversity", name: "Indian Institute of Technology Bombay" },
      ],
      knowsAbout: ["Artificial intelligence", "LLM agents", "OCR for Indian languages", "Speech recognition", "Healthcare AI", "Backend engineering", "Cloud infrastructure"],
      sameAs: data.socials.map((s) => s.link).filter((l) => l.startsWith("https://")),
    },
    {
      "@type": "WebSite",
      "@id": `${data.siteUrl}/#website`,
      url: `${data.siteUrl}/`,
      name: data.name,
      publisher: { "@id": `${data.siteUrl}/#person` },
    },
  ],
};

export default function Home() {
  // The scene is fixed to the viewport; the tall spacer below gives the
  // scroll range that drives the journey. The footer follows in normal flow.
  const spacerRef = useRef(null);
  const [sound, setSound] = useState(null);
  // If WebGL fails the scene shows a message; collapse the scroll range so
  // the footer is one swipe away instead of 21 screens down.
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let api = null;
    import("../components/Journey/sound").then((m) => {
      api = m.createSound();
      setSound(api);
    });
    return () => api && api.dispose();
  }, []);
  return (
    <div className="journey-page" style={{ cursor: "default" }}>
      <Seo
        title={`${data.name} | Founder & CEO, Ayu Health · VP of AI, FusionCyber`}
        path="/"
        type="profile"
        jsonLd={personJsonLd}
      />
      <h1 className="sr-only">
        {data.name}, {data.headerTaglineThree}
      </h1>
      <JourneyNav sound={sound} />
      {/* As tall as the viewport gets (lvh): on phones the address bar sliding
          away then neither resizes the canvas nor jolts the camera. */}
      <div className="fixed inset-x-0 top-0 h-screen z-10 overflow-hidden bg-black" style={{ height: "100lvh" }}>
        <Journey className="absolute inset-0" spacerRef={spacerRef} sound={sound} onFail={() => setFailed(true)}>
          <HeroCopy sound={sound} />
        </Journey>
      </div>
      <div ref={spacerRef} aria-hidden="true" style={{ height: failed ? "100vh" : `${PAGES * 100}vh` }} />
      <SiteFooter sound={sound} credits fade />
    </div>
  );
}
