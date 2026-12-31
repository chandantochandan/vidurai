import {themes as prismThemes} from 'prism-react-renderer';
import type {Config} from '@docusaurus/types';
import type * as Preset from '@docusaurus/preset-classic';

const config: Config = {
  title: 'Vidurai Documentation',
  tagline: 'Local-First Context Intelligence & Governance Platform (v3.0.0-beta.1)',
  favicon: 'img/vidurai-mark.svg',

  url: 'https://docs.vidurai.ai',
  baseUrl: '/',

  organizationName: 'chandantochandan',
  projectName: 'vidurai-docs',

  onBrokenLinks: 'throw',
  markdown: {
    hooks: {
      onBrokenMarkdownLinks: 'warn',
    },
  },

  i18n: {
    defaultLocale: 'en',
    locales: ['en'],
  },

  presets: [
    [
      'classic',
      {
        docs: {
          sidebarPath: './sidebars.ts',
          editUrl: 'https://github.com/chandantochandan/vidurai/tree/main/docs/',
        },
        blog: false,
        theme: {
          customCss: './src/css/custom.css',
        },
      } satisfies Preset.Options,
    ],
  ],

  themeConfig: {
    image: 'img/logo.jpg',
    colorMode: {
      defaultMode: 'dark',
      disableSwitch: false,
      respectPrefersColorScheme: false,
    },
    navbar: {
      title: 'Vidurai',
      logo: {
        alt: 'Vidurai',
        src: 'img/vidurai-mark.svg',
      },
      items: [
        {
          type: 'docSidebar',
          sidebarId: 'tutorialSidebar',
          position: 'left',
          label: 'Docs',
        },
        {
          to: '/docs/quickstart',
          label: 'Quickstart',
          position: 'left',
        },
        {
          href: 'https://pypi.org/project/vidurai/',
          label: 'PyPI',
          position: 'left',
        },
        {
          href: 'https://vidurai.ai',
          label: 'vidurai.ai',
          position: 'right',
        },
        {
          href: 'https://github.com/chandantochandan/vidurai',
          label: 'GitHub',
          position: 'right',
        },
      ],
    },
    footer: {
      style: 'dark',
      links: [
        {
          title: 'Documentation',
          items: [
            {
              label: 'Introduction',
              to: '/docs/intro',
            },
            {
              label: 'Installation',
              to: '/docs/installation',
            },
            {
              label: 'Quickstart',
              to: '/docs/quickstart',
            },
          ],
        },
        {
          title: 'Project',
          items: [
            {
              label: 'GitHub',
              href: 'https://github.com/chandantochandan/vidurai',
            },
            {
              label: 'PyPI',
              href: 'https://pypi.org/project/vidurai/',
            },
            {
              label: 'Main Website',
              href: 'https://vidurai.ai',
            },
          ],
        },
        {
          title: 'Architecture',
          items: [
            {
              label: 'Vismriti 3.0 Engine',
              to: '/docs/architecture/vismriti-engine',
            },
            {
              label: 'API & CLI Reference',
              to: '/docs/api-reference',
            },
          ],
        },
      ],
      copyright: `Copyright © ${new Date().getFullYear()} Vidurai · विस्मृति भी विद्या है · MIT License`,
    },
    prism: {
      theme: prismThemes.github,
      darkTheme: prismThemes.dracula,
    },
  } satisfies Preset.ThemeConfig,
};

export default config;
