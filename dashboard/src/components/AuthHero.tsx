import { Brand } from "./Brand";
import { Alert, Eye, Spark } from "./Icons";

const FEATURES = [
  {
    icon: <Alert size={16} />,
    title: "Critical first",
    text: "Complaints where money or a code was already lost rise to the top of the inbox.",
  },
  {
    icon: <Spark size={16} />,
    title: "AI summaries, clearly labelled",
    text: "Every summary is marked as AI. The citizen's approved statement is always shown in full.",
  },
  {
    icon: <Eye size={16} />,
    title: "Identity viewing is logged",
    text: "Names, NIC and phone numbers stay hidden until an officer asks, and every view is recorded.",
  },
];

/** The left half of the sign-in and sign-up pages. */
export function AuthHero() {
  return (
    <section className="signin-hero">
      <Brand />
      <div>
        <h2>Every scam complaint, in one calm place.</h2>
        <p>
          Complaints filed by citizens in the Suraksha-Pay app arrive here with an approved
          statement, the masked message and the warning signs found.
        </p>
      </div>
      <ul className="features">
        {FEATURES.map((f) => (
          <li key={f.title}>
            <span className="f-icon">{f.icon}</span>
            <span>
              <strong>{f.title}</strong>
              {f.text}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}
