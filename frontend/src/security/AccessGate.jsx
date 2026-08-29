import React,{useEffect,useState} from "react";
import {apiFetch,getToken} from "./apiFetch.js";
import {canOpenRoute,normalizeAccess,readAccess,storeAccess} from "./access.js";

const PUBLIC_PATHS=new Set(["/","/login","/business-invitation","/invoice"]);

export default function AccessGate({path,children}){
  const token=getToken();
  const [profile,setProfile]=useState(()=>readAccess());
  const [loading,setLoading]=useState(!PUBLIC_PATHS.has(path)&&!!token&&!readAccess());
  const [error,setError]=useState("");

  useEffect(()=>{
    if(PUBLIC_PATHS.has(path)){setLoading(false);return;}
    if(!token){window.location.replace("/login");return;}
    let live=true;

    (async()=>{
      try{
        setLoading(true);
        setError("");
        const data=await apiFetch("/my-account/summary",{
          method:"GET",
          permission:"MY_ACCOUNT_READ"
        });
        if(!live)return;
        const next=normalizeAccess(data);
        storeAccess(next);
        setProfile(next);
      }catch(err){
        if(!live)return;
        if(err?.status===401){window.location.replace("/login");return;}
        if(err?.status===404){setError("The access profile endpoint /api/my-account/summary was not found.");return;}
        setError(err?.message||"Unable to load access profile.");
      }finally{
        if(live)setLoading(false);
      }
    })();

    return()=>{live=false;};
  },[path,token]);

  if(PUBLIC_PATHS.has(path))return children;
  if(loading)return <main className="react-access-state"><img src="/assets/logo.png" alt="SMEGROW"/><h2>Loading your workspace…</h2><p>Checking the features available to your business role.</p></main>;
  if(error&&!profile)return <main className="react-access-state"><img src="/assets/logo.png" alt="SMEGROW"/><h2>Access could not be verified</h2><p>{error}</p><button onClick={()=>window.location.reload()}>Try again</button></main>;
  if(!canOpenRoute(profile,path))return <main className="react-access-state"><img src="/assets/logo.png" alt="SMEGROW"/><h2>Feature unavailable</h2><p>This feature is not included in your current permissions.</p><a href="/dashboard">Return to dashboard</a></main>;
  return children;
}
