// Spec 007 FR-023: every page says this is a demo, not a government system.
export const DEMO_NOTICE = "Demo portal for DevFest AI Kasthiram. Not a government system.";

export function DemoNotice() {
  return (
    <div className="demo-notice" role="note">
      {DEMO_NOTICE}
    </div>
  );
}
