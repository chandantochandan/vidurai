import type {ReactNode} from 'react';
import Link from '@docusaurus/Link';
import Heading from '@theme/Heading';
import styles from './styles.module.css';

type FeatureItem = {
  title: string;
  icon: ReactNode;
  description: ReactNode;
  linkTo: string;
  linkLabel: string;
};

const FeatureList: FeatureItem[] = [
  {
    title: 'Governed Context & Continuity',
    icon: (
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
        <path d="M12 2L2 7l10 5 10-5-10-5z" />
        <path d="M2 17l10 5 10-5" />
        <path d="M2 12l10 5 10-5" />
      </svg>
    ),
    description: (
      <>
        Canonical <code>ContextCompiler</code> with deterministic hybrid scoring, structured ADR
        decisions, epistemic firewall, and instant <code>vidurai resume</code> continuity briefs.
      </>
    ),
    linkTo: '/docs/quickstart',
    linkLabel: 'Try vidurai resume →',
  },
  {
    title: 'Vismriti 3.0 Lifecycle',
    icon: (
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
        <rect x="2" y="4" width="20" height="5" rx="1" />
        <path d="M4 9v9a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9" />
        <path d="M10 13h4" />
      </svg>
    ),
    description: (
      <>
        Deterministic policy-driven compaction, reversible <code>.jsonl.gz</code> cold archives with
        SHA-256 verification, and 100% confirmed decision survival across hygiene cycles.
      </>
    ),
    linkTo: '/docs/architecture/vismriti-engine',
    linkLabel: 'Read Vismriti 3.0 →',
  },
  {
    title: '31-Tool MCP & Local AI Runtime',
    icon: (
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
        <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
        <path d="m9 12 2 2 4-4" />
      </svg>
    ),
    description: (
      <>
        Permissioned stdio MCP gateway with unified <code>PIISanitizer</code>,{' '}
        <code>UNTRUSTED_DATA_BOUNDARY</code> framing, and optional <code>LOCAL_ONLY</code>{' '}
        OpenAI-compatible inference with RAM/swap circuit breaker.
      </>
    ),
    linkTo: '/docs/api-reference',
    linkLabel: 'Explore API & MCP →',
  },
];

export default function HomepageFeatures(): ReactNode {
  return (
    <section className={styles.features}>
      <div className="container">
        <div className={styles.grid}>
          {FeatureList.map((item) => (
            <div key={item.title} className={styles.card}>
              <div className={styles.iconWrap} aria-hidden="true">
                {item.icon}
              </div>
              <Heading as="h3" className={styles.cardTitle}>
                {item.title}
              </Heading>
              <p className={styles.cardBody}>{item.description}</p>
              <Link className={styles.cardLink} to={item.linkTo}>
                {item.linkLabel}
              </Link>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
