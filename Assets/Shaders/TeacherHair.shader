// Umman Mekdep - öğretmen saç/kaş/kirpik kartları (URP, mobil).
// URP Lit'in kendi aydınlatma kodu (LitInput.hlsl + LitForwardPass.hlsl), iki geçiş (klasik saç yöntemi):
//  1) Çekirdek: alfa >= _Cutoff (0,85) olan pikseller opak gibi, derinlik yazarak (kartlar ve saç kabuğu
//     birbirini doğru örter; sıralama sorunu yok).
//  2) Saçak: çekirdeğin olmadığı yumuşak kenar (alfa 0,02 .. 0,85) alfa karışımıyla, derinlik yazmadan
//     (yumuşak saç çizgisi, kaş ve kirpik uçları; Blender önizlemesindeki gibi).
// Faz 4c: saç kabuğunun silueti (yüzey bakışa teğet olduğunda) alfa yumuşakça azalır: yakın planda saçın tepe/arka
// kenarı köşeli görünmez. Yalnız Cards atlasının saç bölgesinde (v >= 0,25; kaş/kirpik altta, teacher_spec.ATLAS).
// Çift yüzlü. AlphaTest kuyruğunda: opak cilt/kumaştan sonra çizilir. URP/Lit'in saydam modu kullanılamaz:
// malzeme her yüklendiğinde doğrulanır ve derinlik yazımı kapatılır.
Shader "Umman Mekdep/Teacher Hair"
{
    Properties
    {
        [MainTexture] _BaseMap("Albedo", 2D) = "white" {}
        [MainColor] _BaseColor("Color", Color) = (1, 1, 1, 1)
        _Cutoff("Alpha Cutoff", Range(0.0, 1.0)) = 0.85
        _Smoothness("Smoothness", Range(0.0, 1.0)) = 1.0
        _Metallic("Metallic", Range(0.0, 1.0)) = 1.0
        _MetallicGlossMap("Metallic", 2D) = "white" {}
        _SpecColor("Specular", Color) = (0.2, 0.2, 0.2)
        _SpecGlossMap("Specular", 2D) = "white" {}
        _BumpScale("Scale", Float) = 1.0
        _BumpMap("Normal Map", 2D) = "bump" {}
        _Parallax("Scale", Range(0.005, 0.08)) = 0.005
        _ParallaxMap("Height Map", 2D) = "black" {}
        _OcclusionStrength("Strength", Range(0.0, 1.0)) = 1.0
        _OcclusionMap("Occlusion", 2D) = "white" {}
        [HDR] _EmissionColor("Color", Color) = (0, 0, 0)
        _EmissionMap("Emission", 2D) = "white" {}
        _DetailMask("Detail Mask", 2D) = "white" {}
        _DetailAlbedoMapScale("Scale", Range(0.0, 2.0)) = 1.0
        _DetailAlbedoMap("Detail Albedo x2", 2D) = "linearGrey" {}
        _DetailNormalMapScale("Scale", Range(0.0, 2.0)) = 1.0
        _DetailNormalMap("Normal Map", 2D) = "bump" {}
        _ClearCoatMask("_ClearCoatMask", Float) = 0.0
        _ClearCoatSmoothness("_ClearCoatSmoothness", Float) = 0.0

        // URP Lit ile uyum (LitInput.hlsl bunları okur); çizim durumu aşağıda sabit
        [HideInInspector] _Surface("__surface", Float) = 0.0
        [HideInInspector] _AlphaClip("__clip", Float) = 1.0
        [HideInInspector] _WorkflowMode("WorkflowMode", Float) = 1.0
        [HideInInspector] _EnvironmentReflections("Environment Reflections", Float) = 1.0
        [HideInInspector] _SpecularHighlights("Specular Highlights", Float) = 1.0
        [HideInInspector] _ReceiveShadows("Receive Shadows", Float) = 1.0
        [HideInInspector] _QueueOffset("Queue offset", Float) = 0.0
    }

    SubShader
    {
        Tags { "RenderType" = "TransparentCutout" "RenderPipeline" = "UniversalPipeline" "Queue" = "AlphaTest" "IgnoreProjector" = "True" }
        LOD 300

        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode" = "UniversalForward" }

            ZWrite On
            ZTest LEqual
            Cull Off

            HLSLPROGRAM
            #pragma target 2.0
            #pragma vertex LitPassVertex
            #pragma fragment CoreFragment

            #pragma shader_feature_local _NORMALMAP
            #pragma shader_feature_local_fragment _ALPHATEST_ON
            #pragma shader_feature_local_fragment _METALLICSPECGLOSSMAP

            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile _ _ADDITIONAL_LIGHTS
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH

            #include "Packages/com.unity.render-pipelines.universal/Shaders/LitInput.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/Shaders/LitForwardPass.hlsl"

            // Faz 4c: saç bölgesinde siluet yumuşatma (bkz. dosya başı)
            #define HAIR_ATLAS_MIN_V 0.25
            #define HAIR_SIL_EDGE0 0.0
            #define HAIR_SIL_EDGE1 0.18

            half HairSilhouette(Varyings input)
            {
                if (input.uv.y < HAIR_ATLAS_MIN_V)
                {
                    return 1.0h;
                }
                half3 v = GetWorldSpaceNormalizeViewDir(input.positionWS);
                half ndv = abs(dot(normalize(input.normalWS), v));
                return smoothstep(HAIR_SIL_EDGE0, HAIR_SIL_EDGE1, ndv);
            }

            void CoreFragment(Varyings input, out half4 outColor : SV_Target0)
            {
                half a = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, input.uv).a * _BaseColor.a * HairSilhouette(input);
                clip(a - _Cutoff);
                LitPassFragment(input, outColor);
            }
            ENDHLSL
        }

        Pass
        {
            Name "HairFringe"
            Tags { "LightMode" = "SRPDefaultUnlit" }

            Blend SrcAlpha OneMinusSrcAlpha, One OneMinusSrcAlpha
            ZWrite Off
            ZTest Less // çekirdeğin yazdığı derinlikte (aynı yüzey) tekrar çizilmez
            Cull Off

            HLSLPROGRAM
            #pragma target 2.0
            #pragma vertex LitPassVertex
            #pragma fragment FringeFragment

            #define _SURFACE_TYPE_TRANSPARENT 1
            #pragma shader_feature_local _NORMALMAP
            #pragma shader_feature_local_fragment _METALLICSPECGLOSSMAP

            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile _ _ADDITIONAL_LIGHTS
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH

            #include "Packages/com.unity.render-pipelines.universal/Shaders/LitInput.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/Shaders/LitForwardPass.hlsl"

            #define FRINGE_MIN_ALPHA 0.02

            // Faz 4c: saç bölgesinde siluet yumuşatma (bkz. dosya başı)
            #define HAIR_ATLAS_MIN_V 0.25
            #define HAIR_SIL_EDGE0 0.0
            #define HAIR_SIL_EDGE1 0.18

            half HairSilhouette(Varyings input)
            {
                if (input.uv.y < HAIR_ATLAS_MIN_V)
                {
                    return 1.0h;
                }
                half3 v = GetWorldSpaceNormalizeViewDir(input.positionWS);
                half ndv = abs(dot(normalize(input.normalWS), v));
                return smoothstep(HAIR_SIL_EDGE0, HAIR_SIL_EDGE1, ndv);
            }

            half4 FringeFragment(Varyings input) : SV_Target
            {
                half a = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, input.uv).a * _BaseColor.a * HairSilhouette(input);
                clip(a - FRINGE_MIN_ALPHA);
                half4 color;
                LitPassFragment(input, color);
                color.a = a;
                return color;
            }
            ENDHLSL
        }

        Pass
        {
            Name "ShadowCaster"
            Tags { "LightMode" = "ShadowCaster" }

            ZWrite On
            ZTest LEqual
            ColorMask 0
            Cull Off

            HLSLPROGRAM
            #pragma target 2.0
            #pragma vertex ShadowPassVertex
            #pragma fragment ShadowPassFragment

            #pragma shader_feature_local _ALPHATEST_ON
            #pragma multi_compile_vertex _ _CASTING_PUNCTUAL_LIGHT_SHADOW

            #include "Packages/com.unity.render-pipelines.universal/Shaders/LitInput.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/Shaders/ShadowCasterPass.hlsl"
            ENDHLSL
        }
    }

    FallBack "Universal Render Pipeline/Lit"
}
