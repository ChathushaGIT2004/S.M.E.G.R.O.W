import React from 'react';
import {PAGE_DATA} from './pageData.js';
import {ROUTE_ALIASES} from './routes.js';
import LegacyFeatureHost from './components/LegacyFeatureHost.jsx';
import AccessGate from './security/AccessGate.jsx';

export default function App(){
  const path=ROUTE_ALIASES[location.pathname]||location.pathname;
  const page=PAGE_DATA[path];
  if(!page){
    return <main className="react-not-found"><img src="/assets/logo.png" alt="SMEGROW"/><h1>Page not found</h1><a href="/">Return home</a></main>;
  }
  return <AccessGate path={path}><LegacyFeatureHost page={page} path={path}/></AccessGate>;
}
