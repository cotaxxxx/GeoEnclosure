"""Reconstruct the parameter leaves from ordered critical vertices and open monotone arcs."""
from fractions import Fraction as Q
from exact import CFG,Unresolved,overlap,require,unpack

# Codes represent endpoint heights only on the physical half-line beta>=0.
ENDS=(("negative","infinity"),("minus_infinity","zero"),("zero","infinity"),("infinity","negative"))


def axes(roots):
    for p,group in enumerate(roots):
        prev=None
        for r in group:
            lo,hi=unpack(r["v"])
            require(r["piece"]==p and r["location"]=="axis" and r["orbit"]==3,"axial orbit metadata")
            require(hi-lo<=Q(1,1<<CFG["point_bits"]),"coordinate width")
            require(prev is None or prev<lo,"non-separated roots")
            prev=hi
    return [len(g) for g in roots]


def point_summary(roots,mu):
    counts=axes(roots)
    center=int(mu==1)
    return {"roots":roots,"by_piece":counts,"off_axis":0,"center":center,"total":3*sum(counts)+center}


def vertices(roots,ends):
    axes(roots)
    critical=[]
    for p,group in enumerate(roots):
        for i,r in enumerate(group):
            if r["height_sign"]>0:
                lo,hi=unpack(r["beta"])
                m=unpack(r["mu"])
                require(0<lo<=hi and m==(1/(1+hi),1/(1+lo)),"critical value transformation")
                require(m[1]-m[0]<=Q(1,1<<CFG["mu_width_bits"]),"critical mu width")
                critical.append((lo,hi,f"J{p}.{i}",r))
            else:
                require(unpack(r["beta"])[1]<0,"negative height ambiguous")
    critical.sort(key=lambda e:e[0])
    if any(a[1]>=b[0] for a,b in zip(critical,critical[1:])):
        raise Unresolved("critical heights not strictly separated")
    ids=[e[2] for e in critical]
    end_rank={"negative":-2,"minus_infinity":-2,"zero":0,"infinity":2*len(ids)+2}
    paths=[]
    for p,group in enumerate(roots):
        middle=[]
        for i,r in enumerate(group):
            name=f"J{p}.{i}"
            rank=2*(1+ids.index(name)) if r["height_sign"]>0 else -2
            middle.append((name,rank))
        paths.append([(f"J{p}.left",end_rank[ends[p][0]]),*middle,(f"J{p}.right",end_rank[ends[p][1]])])
    return paths,ids


def leaf(level,arcs,atoms):
    center=int(level==0)
    return {"beta_rank":level,"arcs":sorted(arcs),"vertices":sorted(atoms),"center":center,
            "off_axis":0,"total":3*(len(arcs)+len(atoms))+center}


def producer_atlas(roots,ends=ENDS):
    paths,ids=vertices(roots,ends)
    rows=[]
    for level in range(2*len(ids)+2):
        arcs=[]
        atoms=[]
        for path in paths:
            for (a,ra),(b,rb) in zip(path,path[1:]):
                if min(ra,rb)<level<max(ra,rb):
                    arcs.append(a+"/"+b)
            atoms.extend(name for name,rank in path[1:-1] if rank==level)
        rows.append(leaf(level,arcs,atoms))
    return {"roots":roots,"positive_vertices_by_increasing_beta":ids,"leaves":rows}


def reader_atlas(roots,ends=ENDS):
    paths,ids=vertices(roots,ends)
    arcs=[[] for _ in range(2*len(ids)+2)]
    atoms=[[] for _ in arcs]
    for path in paths:
        for i,(key,rank) in enumerate(path):
            if i>0:
                start=path[i-1][1]
                a,b=sorted((start,rank))
                for j in range(max(0,a+1),min(b,len(arcs))):
                    arcs[j].append(path[i-1][0]+"/"+key)
            if 0<i<len(path)-1 and 0<=rank<len(atoms):
                atoms[rank].append(key)
    return {"roots":roots,"positive_vertices_by_increasing_beta":ids,
            "leaves":[leaf(j,a,b) for j,(a,b) in enumerate(zip(arcs,atoms))]}


def compare(a,b,global_task):
    ca,cb=axes(a["roots"]),axes(b["roots"])
    require(ca==cb,"roots per signed segment")
    for left,right in zip(a["roots"],b["roots"]):
        for x,y in zip(left,right):
            require(overlap(unpack(x["v"]),unpack(y["v"])),"disjoint root positions")
            if global_task:
                require(x["height_sign"]==y["height_sign"] and overlap(unpack(x["beta"]),unpack(y["beta"])),
                        "critical height mismatch")
                if x["height_sign"]>0:
                    require(overlap(unpack(x["mu"]),unpack(y["mu"])),"misplaced bifurcation")
    for key in (("leaves","positive_vertices_by_increasing_beta") if global_task else ("by_piece","off_axis","center","total")):
        require(a[key]==b[key],f"disagreement: {key}")


def predicted(atlas,mu):
    beta=1/mu-1
    level=0 if beta==0 else 1
    if beta>0:
        for name in atlas["positive_vertices_by_increasing_beta"]:
            p,i=map(int,name[1:].split("."))
            l,h=unpack(atlas["roots"][p][i]["beta"])
            if beta<l:
                break
            if l==h==beta:
                level+=1
                break
            if beta<=h:
                raise Unresolved("fixed mass overlaps unresolved critical enclosure")
            level+=2
    return atlas["leaves"][level]["total"]
