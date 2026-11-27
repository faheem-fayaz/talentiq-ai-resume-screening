/* App.jsx — TalentIQ root: shell + toasts */
import { BrowserRouter } from "react-router-dom";
import Shell from "./components/layout/Shell";
import { ToastProvider } from "./components/ui/toast";

export default function App() {
  return (
    <ToastProvider>
      <BrowserRouter>
        <Shell />
      </BrowserRouter>
    </ToastProvider>
  );
}
