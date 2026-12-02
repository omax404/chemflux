import React from "react";
import { createRoot } from "react-dom/client";
import { Editor } from "ketcher-react";
import { StandaloneStructServiceProvider } from "ketcher-standalone";
import "ketcher-react/dist/index.css";

// Ketcher 3.x ships as a React component; the whole editor is bundled locally
// (Apache-2.0) so the app works fully offline after install.
const structServiceProvider = new StandaloneStructServiceProvider();

export function mountKetcher(element) {
  const root = createRoot(element);
  root.render(
    <Editor
      staticResourcesUrl=""
      structServiceProvider={structServiceProvider}
      onInit={(ketcher) => {
        window.ketcher = ketcher;
        window.dispatchEvent(new Event("ketcher-ready"));
      }}
    />,
  );
  return root;
}
