import {themes as prismThemes} from 'prism-react-renderer';
import type {Config} from '@docusaurus/types';
import type * as Preset from '@docusaurus/preset-classic';

const config: Config = {
  title: 'Vidurai Docs',
  tagline: 'Local-first project continuity and governance for AI coding agents.',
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

  stylesheets: [
    'https://fonts.googleapis.com/css2?family=Geist:wght@400;500;600;700&family=Geist+Mono:wght@400;500&display=swap',
  ],

  i18n: {
    defaultLocale: 'en',
    locales: ['en'],
  },

  presets: [
    [
      'classic',
      {
        docs: {
          routeBasePath: '/',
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
      hideOnScroll: false,
      logo: {
        alt: 'Vidurai',
        src: 'img/vidurai-mark.svg',
      },
      items: [
        {
          to: '/quickstart',
          label: 'Quickstart',
          position: 'left',
        },
        {
          to: '/api-reference',
          label: 'CLI & MCP',
          position: 'left',
        },
        {
          href: 'https://discord.gg/DHdgS8eA',
          label: 'Discord',
          position: 'right',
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
          title: 'Product',
          items: [
            {label: 'Overview', to: '/'},
            {label: 'Quickstart', to: '/quickstart'},
            {label: 'Architecture', to: '/architecture/overview'},
          ],
        },
        {
          title: 'Developers',
          items: [
            {label: 'CLI & MCP Reference', to: '/api-reference'},
            {label: 'Configuration', to: '/configuration'},
            {label: 'GitHub', href: 'https://github.com/chandantochandan/vidurai'},
          ],
        },
        {
          title: 'Community',
          items: [
            {label: 'Discord', href: 'https://discord.gg/DHdgS8eA'},
            {label: 'Contribute', href: 'https://github.com/chandantochandan/vidurai/issues'},
            {label: 'vidurai.ai', href: 'https://vidurai.ai'},
          ],
        },
      ],
      copyright: 'Vidurai · विस्मृति भी विद्या है — Forgetting too is knowledge. · MIT License',
    },
    prism: {
      theme: prismThemes.github,
      darkTheme: prismThemes.dracula,
    },
  } satisfies Preset.ThemeConfig,
};

export default config;
