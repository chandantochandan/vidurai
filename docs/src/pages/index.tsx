import type {ReactNode} from 'react';
import clsx from 'clsx';
import Link from '@docusaurus/Link';
import useDocusaurusContext from '@docusaurus/useDocusaurusContext';
import Layout from '@theme/Layout';
import HomepageFeatures from '@site/src/components/HomepageFeatures';
import Heading from '@theme/Heading';

import styles from './index.module.css';

function HomepageHeader() {
  const {siteConfig} = useDocusaurusContext();
  return (
    <header className={styles.heroBanner}>
      <div className="container">
        <div className={styles.badge}>
          v3.0.0-beta.1 · Local-First · SQLite WAL (Schema v15)
        </div>
        <Heading as="h1" className={styles.title}>
          {siteConfig.title}
        </Heading>
        <p className={styles.subtitle}>
          विस्मृति भी विद्या है — Local-first context intelligence, structured ADR decisions,
          a 31-tool permissioned MCP gateway, and reversible Vismriti 3.0 archival.
        </p>
        <div className={styles.buttons}>
          <Link
            className={clsx('button button--lg', styles.primaryBtn)}
            to="/docs/intro">
            Get Started
          </Link>
          <Link
            className={clsx('button button--lg', styles.secondaryBtn)}
            to="/docs/quickstart">
            Quickstart →
          </Link>
        </div>
      </div>
    </header>
  );
}

export default function Home(): ReactNode {
  const {siteConfig} = useDocusaurusContext();
  return (
    <Layout
      title={`${siteConfig.title}`}
      description="Vidurai v3.0.0-beta.1: local-first context intelligence, structured ADR decisions, 31-tool permissioned MCP gateway, and reversible Vismriti 3.0 archival.">
      <HomepageHeader />
      <main style={{flex: 1, display: 'flex', flexDirection: 'column', justifyContent: 'center'}}>
        <HomepageFeatures />
      </main>
    </Layout>
  );
}
