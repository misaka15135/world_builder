using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using System.Linq;
using System;
using System.Collections.Generic;

public static class UnityCheck {
    const string ScenePath="Assets/Check.unity";

    public static void Import() {
        AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
        var source=AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Lab.glb");
        if(!source) throw new Exception("GLB not imported");
        var scene=EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
        var obj=(GameObject)PrefabUtility.InstantiatePrefab(source);
        obj.name = "LabCheck";
        var gauge = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Gauge.glb");
        if (!gauge) throw new Exception("Gauge not imported");
        var reference = (GameObject)PrefabUtility.InstantiatePrefab(gauge);
        reference.name = "GaugeCheck";
        VerifyGauge(reference);
        Verify(obj);
        if(!EditorSceneManager.SaveScene(scene,ScenePath)) throw new Exception("Save failed");
    }

    public static void Reopen() {
        var scene=EditorSceneManager.OpenScene(ScenePath);
        var roots = scene.GetRootGameObjects();
        VerifyGauge(roots.Single(x => x.name == "GaugeCheck"));
        Verify(roots.Single(x => x.name == "LabCheck"));
    }

    static void VerifyGauge(GameObject root) {
        var transforms = root.GetComponentsInChildren<Transform>(true);
        Transform Find(string id) => transforms.Single(t => t.name == id);
        var metre = Find("metre");
        var size = metre.GetComponentInChildren<Renderer>().bounds.size;
        if (Vector3.Distance(size, Vector3.one) > .01f || metre.parent.name != "rotated")
            throw new Exception("Gauge scale or parent changed: " + size);
        // glTFast flips X on import. Gauge parent rotates +90 deg about WIR Z.
        if (Vector3.Distance(Find("east").position - metre.position, Vector3.back) > .01f ||
            Vector3.Distance(Find("north").position - metre.position, Vector3.right * 1.5f) > .01f ||
            Vector3.Distance(Find("up").position - metre.position, Vector3.up) > .01f)
            throw new Exception("Gauge directions changed");
        Debug.Log("WB_GAUGE " + size);
    }

    static void Verify(GameObject root) {
        var transforms=root.GetComponentsInChildren<Transform>(true);
        var results=new List<string>();
        foreach (var name in new[]{"lamp_01","lamp_02","lamp_03"}) {
            var t=transforms.First(x=>x.name==name);
            if(t.parent.name!="lights") throw new Exception("Parent changed");
            var renderers=t.GetComponentsInChildren<Renderer>(true);
            var b=renderers[0].bounds;
            foreach(var r in renderers) {
                b.Encapsulate(r.bounds);
                if(r.sharedMaterials.Any(m=>!m || !m.shader || m.shader.name.Contains("Error"))) throw new Exception("Missing material");
            }
            if(Math.Abs(b.size.x-(name=="lamp_01" ? 0.88f : 0.68f))>.01f || Math.Abs(b.min.y-3.2f)>.01f)
                throw new Exception("Lamp bounds "+b);
            results.Add(name+" "+b+" "+t.position);
        }
        Debug.Log("WB_VERIFIED "+string.Join(" | ",results));
    }
}
