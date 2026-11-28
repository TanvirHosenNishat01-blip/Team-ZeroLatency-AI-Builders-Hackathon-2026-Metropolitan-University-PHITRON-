import { createContext, useContext, useMemo, useState } from "react";

type ViewValue = {
  advanced: boolean;
  setAdvanced: (value: boolean) => void;
};

const ViewContext = createContext<ViewValue | null>(null);
const KEY = "fp_view";

export function ViewProvider({ children }: { children: React.ReactNode }) {
  const [advanced, setAdvancedState] = useState(() => sessionStorage.getItem(KEY) === "advanced");
  const value = useMemo<ViewValue>(
    () => ({
      advanced,
      setAdvanced: (next) => {
        sessionStorage.setItem(KEY, next ? "advanced" : "simple");
        setAdvancedState(next);
      },
    }),
    [advanced],
  );
  return <ViewContext.Provider value={value}>{children}</ViewContext.Provider>;
}

export function useView() {
  const value = useContext(ViewContext);
  if (!value) throw new Error("ViewProvider missing");
  return value;
}
