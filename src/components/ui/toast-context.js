/* Shared toast context + hook (kept out of the component file for fast refresh). */
import { createContext, useContext } from "react";

export const ToastContext = createContext(() => {});
export const useToast = () => useContext(ToastContext);
