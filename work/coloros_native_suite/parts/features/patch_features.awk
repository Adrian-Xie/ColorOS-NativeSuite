# Edit only named feature elements. Preserve all other XML, including comments.
function fail(s) { print s > "/dev/stderr"; failed=1; exit 2 }
function find_tag_end(s,    i,n,c,q) {
  n=length(s); q=""
  for(i=2;i<=n;i++) {
    c=substr(s,i,1)
    if(q!="") {
      if(c==q) q=""
    } else if(c=="\"" || c==sprintf("%c",39)) {
      q=c
    } else if(c==">") {
      return i
    }
  }
  return 0
}
function is_self_closing_tag(t) {
  return (t ~ /\/[[:space:]]*>$/)
}
function is_root_tag(t, r,    prefix,nextc) {
  prefix="<" r
  if(substr(t,1,length(prefix))!=prefix) return 0
  nextc=substr(t,length(prefix)+1,1)
  return (nextc=="" || nextc==">" || nextc=="/" || nextc ~ /[[:space:]]/)
}
function feature_name(t,    i,n,c,kstart,key,q,vstart,val) {
  n=length(t)
  i=2
  while(i<=n && substr(t,i,1) !~ /[[:space:]>\/]/) i++
  while(i<=n) {
    while(i<=n && substr(t,i,1) ~ /[[:space:]]/) i++
    c=substr(t,i,1)
    if(c=="" || c==">" || c=="/") break
    kstart=i
    while(i<=n && substr(t,i,1) !~ /[[:space:]=>\/]/) i++
    key=substr(t,kstart,i-kstart)
    while(i<=n && substr(t,i,1) ~ /[[:space:]]/) i++
    if(substr(t,i,1)!="=") continue
    i++
    while(i<=n && substr(t,i,1) ~ /[[:space:]]/) i++
    q=substr(t,i,1)
    if(q!="\"" && q!=sprintf("%c",39)) return ""
    i++; vstart=i
    while(i<=n && substr(t,i,1)!=q) i++
    if(i>n) return ""
    val=substr(t,vstart,i-vstart)
    i++
    if(key=="name") return val
  }
  return ""
}
function build_additions(    i,out) {
  out=""
  for(i=1;i<=nadd;i++) {
    if(!seen[add[i]]) {
      out=out "\t<" element " name=\"" add[i] "\"" (argument[add[i]]?" args=\"" argument[add[i]] "\"":"") "/>\n"
    }
  }
  return out
}
BEGIN {
  if(kind=="app") {
    root="extend_features"; element="app_feature"
    add[1]="com.android.launcher.support_stack_recents"
    add[2]="com.android.launcher_card_force_enable"
    add[3]="com.android.launcher_group_card_force_enable"
    argument[add[3]]="boolean:true"
    nadd=3
    remove["com.oplus.wallpapers.LIGHT_WEIGHT_OS_FUNC"]=1
    remove["speechassist.cui.device.light.low"]=1
    remove["speechassist.cui.device.light"]=1
    remove["oplus.software.launcher_assistantscreen.disable_seedling_card"]=1
    remove["oplus.software.launcher_assistantscreen.disable_seedling_container"]=1
    remove["com.oplus.assistantscreen.advice_disable"]=1
  } else if(kind=="oplus") {
    root="oplus-config"; element="oplus-feature"
    add[1]="oplus.software.support_fluid_entry"
    add[2]="oplus.software.fluid_replace_ntf"; nadd=2
    remove["oplus.software.support_lite_livealert"]=1
  } else fail("Unknown feature kind")
}
{ document=document $0 "\n" }
END {
  if(failed)exit 2
  rest=document; result=""; opened=0; closed=0
  while(length(rest)) {
    start=index(rest,"<")
    if(!start){result=result rest; break}
    result=result substr(rest,1,start-1); rest=substr(rest,start)
    if(substr(rest,1,4)=="<!--") {
      e=index(rest,"-->"); if(!e)fail("Unterminated XML comment")
      e+=2
    } else if(substr(rest,1,9)=="<![CDATA[") {
      e=index(rest,"]]>"); if(!e)fail("Unterminated CDATA")
      e+=2
    } else {
      e=find_tag_end(rest); if(!e)fail("Unterminated XML tag")
    }
    tag=substr(rest,1,e); rest=substr(rest,e+1)
    if(is_root_tag(tag, root)) {
      if(is_self_closing_tag(tag)) {
        opened++; closed++
        if(primary==1) {
          open_tag=tag
          sub(/[[:space:]]*\/[[:space:]]*>$/, ">", open_tag)
          result=result open_tag "\n" build_additions() "</" root ">"
          continue
        }
        result=result tag
        continue
      }
      opened++
    }
    if(tag ~ ("^</" root "[[:space:]]*>$")) {
      closed++
      if(primary==1) result=result build_additions()
    }
    if(tag ~ ("^<" element "[[:space:]]")) {
      name=feature_name(tag)
      if(name in remove) {
        if(!is_self_closing_tag(tag)) fail("Nonempty target feature: " name)
        continue
      }
      replace=0
      if(primary==1) for(i=1;i<=nadd;i++) if(name==add[i]) replace=1
      if(replace) {
        if(!is_self_closing_tag(tag)) fail("Nonempty target feature: " name)
        if(seen[name]++) continue
        tag="<" element " name=\"" name "\"" (argument[name]?" args=\"" argument[name] "\"":"") "/>"
      }
    }
    result=result tag
  }
  if(opened!=1||closed!=1) fail("Unexpected feature XML root")
  printf "%s",result
}
