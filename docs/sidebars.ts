import type {SidebarsConfig} from '@docusaurus/plugin-content-docs';

const sidebars: SidebarsConfig = {
  docsSidebar: [
    'intro',
    'installation',
    'quickstart',
    {
      type: 'category',
      label: 'Architecture',
      collapsed: false,
      items: [
        'architecture/overview',
        'architecture/vismriti-engine',
      ],
    },
    'configuration',
    'api-reference',
    'integrations/custom-integration',
    'guides/troubleshooting',
    'faq',
  ],
};

export default sidebars;
