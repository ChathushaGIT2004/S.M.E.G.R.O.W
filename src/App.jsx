import React from 'react';
import LegacyFeatureHost from './components/LegacyFeatureHost.jsx';
import {AUTH_PAGE} from './features/auth/page.js';

export default function App(){
  return <LegacyFeatureHost page={AUTH_PAGE} path="/login"/>;
}
