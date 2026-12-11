import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App";
import { AuthProvider } from "./lib/auth";
import { VocabProvider } from "./lib/vocab";
import "./index.css";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <BrowserRouter>
      <VocabProvider>
        <AuthProvider>
          <App />
        </AuthProvider>
      </VocabProvider>
    </BrowserRouter>
  </React.StrictMode>,
);
