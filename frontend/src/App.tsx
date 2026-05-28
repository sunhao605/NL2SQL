import { BrowserRouter } from "react-router-dom";

import AppRoutes from "./AppRoutes";

export default function App() {
  return (
    <div className="app-root">
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </div>
  );
}
