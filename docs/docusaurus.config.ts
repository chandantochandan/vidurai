import {themes as prismThemes} from 'prism-react-renderer';
import type {Config} from '@docusaurus/types';
import type * as Preset from '@docusaurus/preset-classic';

const config: Config = {
  title: 'Vidurai Docs',
  tagline: 'Persistent memory for AI coding agents.',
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
          title: 'Docs',
          items: [
            {label: 'Overview', to: '/'},
            {label: 'Installation', to: '/installation'},
            {label: 'Quickstart', to: '/quickstart'},
          ],
        },
        {
          title: 'Reference',
          items: [
            {label: 'Architecture', to: '/architecture/overview'},
            {label: 'CLI & MCP', to: '/api-reference'},
            {label: 'Configuration', to: '/configuration'},
          ],
        },
        {
          title: 'Project',
          items: [
            {label: 'vidurai.ai', href: 'https://vidurai.ai'},
            {label: 'GitHub', href: 'https://github.com/chandantochandan/vidurai'},
            {label: 'PyPI', href: 'https://pypi.org/project/vidurai/'},
          ],
        },
      ],
      copyright: `Vidurai · MIT License`,
    },
    prism: {
      theme: prismThemes.github,
      darkTheme: prismThemes.dracula,
    },
  } satisfies Preset.ThemeConfig,
};

export default config;
