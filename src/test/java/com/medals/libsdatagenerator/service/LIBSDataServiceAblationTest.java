package com.medals.libsdatagenerator.service;

import com.medals.libsdatagenerator.model.InstrumentProfile;
import com.medals.libsdatagenerator.model.MaterialFamilyProfile;
import com.medals.libsdatagenerator.model.PlasmaZone;
import com.medals.libsdatagenerator.model.UserInputConfig;
import com.medals.libsdatagenerator.sampler.PlasmaTempSampler;
import com.medals.libsdatagenerator.util.SpectrumUtils;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.util.Arrays;
import java.util.List;
import java.util.Random;

import static org.junit.jupiter.api.Assertions.*;

class LIBSDataServiceAblationTest {

    private LIBSDataService service;
    private InstrumentProfile profile;
    private List<PlasmaZone> twoZonesWithAbsorption;
    private List<double[]> zoneSpectra;
    private double[] spectralResponse;
    private double scaleFactor;

    @BeforeEach
    void setUp() {
        service = new LIBSDataService();
        spectralResponse = new double[]{0.2, 1.5, 0.8, 1.2};
        profile = new InstrumentProfile();
        profile.setInstrumentName("LSA");
        profile.setWavelengthGrid(new double[]{350.0, 450.0, 550.0, 650.0});
        profile.setSpectralResponse(spectralResponse.clone());
        profile.setEmissionScale("absolute");
        profile.setFinotelloNoiseBeta(0.0);

        PlasmaZone hotZone = new PlasmaZone(0, 1.2, 0.05, 5.0e17, 0.05, 0.7, 0.0);
        PlasmaZone coolZone = new PlasmaZone(1, 0.6, 0.05, 5.0e17, 0.05, 0.3, 4.6);
        twoZonesWithAbsorption = List.of(hotZone, coolZone);

        MaterialFamilyProfile fam = new MaterialFamilyProfile("Aluminium_Casting_Alloy");
        fam.setPlasmaZones(twoZonesWithAbsorption);
        fam.setScaleFactor(2.0e-4);
        fam.setResolution(3000);
        profile.addMaterialFamilyProfile(fam);

        scaleFactor = 2.0e-4;
        zoneSpectra = List.of(
                new double[]{1.0e6, 2.0e6, 5.0e5, 1.0e5},
                new double[]{2.0e5, 1.0e6, 1.0e5, 5.0e4}
        );
    }

    @Test
    @DisplayName("Default synthesis (no ablation flags) matches combineNZones + applyInstrumentResponseAndNoise bit-for-bit")
    void testDefaultSynthesisParity() {
        UserInputConfig config = new UserInputConfig();
        config.noSpectralResponse = false;
        config.noSelfAbsorption = false;

        double[] actual = service.synthesizeZonesWithAblationFlags(
                zoneSpectra, twoZonesWithAbsorption, profile, scaleFactor, config, new Random(42L));

        double[] expectedCombined = SpectrumUtils.combineNZones(zoneSpectra, twoZonesWithAbsorption);
        double[] expected = SpectrumUtils.applyInstrumentResponseAndNoise(
                expectedCombined, profile.getSpectralResponse(), scaleFactor, 0.0, new Random(42L), "absolute");

        assertArrayEquals(expected, actual, 1e-12);
    }

    @Test
    @DisplayName("-nsr bypasses spectralResponse (R(lambda)=1) while keeping scaleFactor and leaving InstrumentProfile unmutated")
    void testNoSpectralResponseAblation() {
        UserInputConfig config = new UserInputConfig();
        config.noSpectralResponse = true;
        config.noSelfAbsorption = false;

        double[] origResponseBefore = profile.getSpectralResponse().clone();

        double[] actual = service.synthesizeZonesWithAblationFlags(
                zoneSpectra, twoZonesWithAbsorption, profile, scaleFactor, config, new Random(42L));

        double[] expectedCombined = SpectrumUtils.combineNZones(zoneSpectra, twoZonesWithAbsorption);
        double[] expected = SpectrumUtils.applyInstrumentResponseAndNoise(
                expectedCombined, null, scaleFactor, 0.0, new Random(42L), "absolute");

        assertArrayEquals(expected, actual, 1e-12);
        // Must differ from response-weighted result on channels where R(lambda) != 1.0
        assertNotEquals(expected[0] * spectralResponse[0], actual[0], 1e-6);
        // InstrumentProfile spectralResponse array must remain untouched
        assertArrayEquals(origResponseBefore, profile.getSpectralResponse(), 1e-15);
    }

    @Test
    @DisplayName("-nsa forces kAbsorption=0 (optically thin superposition) without mutating original PlasmaZone instances")
    void testNoSelfAbsorptionAblation() {
        UserInputConfig config = new UserInputConfig();
        config.noSpectralResponse = false;
        config.noSelfAbsorption = true;

        double[] actual = service.synthesizeZonesWithAblationFlags(
                zoneSpectra, twoZonesWithAbsorption, profile, scaleFactor, config, new Random(42L));

        // Pure optically thin superposition: V0*d0 + V1*d1, multiplied by R(lambda) and scaleFactor
        double[] expected = new double[4];
        for (int i = 0; i < 4; i++) {
            double thin = 0.7 * zoneSpectra.get(0)[i] + 0.3 * zoneSpectra.get(1)[i];
            expected[i] = thin * spectralResponse[i] * scaleFactor;
        }

        double[] withAbsorption = SpectrumUtils.applyInstrumentResponseAndNoise(
                SpectrumUtils.combineNZones(zoneSpectra, twoZonesWithAbsorption),
                spectralResponse, scaleFactor, 0.0, new Random(42L), "absolute");

        assertArrayEquals(expected, actual, 1e-9);
        // Channel 1 has maximum cool-zone opacity (d_tilde=1.0 -> exp(-4.6) attenuation), so thin >> absorbed
        assertTrue(actual[1] > withAbsorption[1] * 2.0,
                "Optically thin -nsa spectrum must be significantly higher at strongly absorbing peak");
        // Original PlasmaZone kAbsorption must NOT be mutated
        assertEquals(4.6, twoZonesWithAbsorption.get(1).getKAbsorption(), 1e-12);
    }

    @Test
    @DisplayName("Combined -nsr and -nsa yields exact optically thin unity-response synthesis (Arm A2)")
    void testCombinedNoSpectralResponseAndNoSelfAbsorption() {
        UserInputConfig config = new UserInputConfig();
        config.noSpectralResponse = true;
        config.noSelfAbsorption = true;

        double[] actual = service.synthesizeZonesWithAblationFlags(
                zoneSpectra, twoZonesWithAbsorption, profile, scaleFactor, config, new Random(42L));

        double[] expected = new double[4];
        for (int i = 0; i < 4; i++) {
            expected[i] = (0.7 * zoneSpectra.get(0)[i] + 0.3 * zoneSpectra.get(1)[i]) * scaleFactor;
        }

        assertArrayEquals(expected, actual, 1e-9);
        assertEquals(4.6, twoZonesWithAbsorption.get(1).getKAbsorption(), 1e-12);
        assertArrayEquals(spectralResponse, profile.getSpectralResponse(), 1e-15);
    }

    @Test
    @DisplayName("Arm A0 (-ntz + -nsr) yields single-zone unity-response synthesis on the 2048/profile detector grid")
    void testArmA0SingleZoneNoSpectralResponse() {
        UserInputConfig config = new UserInputConfig();
        config.twoZone = false;
        config.noSpectralResponse = true;
        config.noSelfAbsorption = false;

        List<PlasmaZone> singleZone = List.of(new PlasmaZone(0, 1.0, 0.05, 1.0e17, 0.08, 1.0, 0.0));
        List<double[]> singleSpec = List.of(zoneSpectra.get(0));

        double[] actual = service.synthesizeZonesWithAblationFlags(
                singleSpec, singleZone, profile, scaleFactor, config, new Random(42L));

        double[] expected = Arrays.stream(zoneSpectra.get(0)).map(v -> v * scaleFactor).toArray();
        assertArrayEquals(expected, actual, 1e-9);
    }

    @Test
    @DisplayName("-nsa and -nsr apply uniformly across PlasmaTempSampler (-v -vm 2) variations without mutating sampled zones")
    void testAblationFlagsAcrossPlasmaTempVariations() {
        UserInputConfig config = new UserInputConfig();
        config.noSpectralResponse = true;
        config.noSelfAbsorption = true;

        List<List<PlasmaZone>> sampledVariations = PlasmaTempSampler.getInstance()
                .sample(twoZonesWithAbsorption, 5, 0.05, 42L);
        assertFalse(sampledVariations.isEmpty());

        for (List<PlasmaZone> variedZones : sampledVariations) {
            double origCoolK = variedZones.get(1).getKAbsorption();
            double[] actual = service.synthesizeZonesWithAblationFlags(
                    zoneSpectra, variedZones, profile, scaleFactor, config, new Random(42L));

            double v0 = variedZones.get(0).getVolumeFraction();
            double v1 = variedZones.get(1).getVolumeFraction();
            double[] expected = new double[4];
            for (int i = 0; i < 4; i++) {
                expected[i] = (v0 * zoneSpectra.get(0)[i] + v1 * zoneSpectra.get(1)[i]) * scaleFactor;
            }
            assertArrayEquals(expected, actual, 1e-9);
            assertEquals(origCoolK, variedZones.get(1).getKAbsorption(), 1e-12);
        }
    }

    @Test
    @DisplayName("-nsa with null plasmaZones delegates to combineNZones IllegalArgumentException rather than NPE")
    void testNoSelfAbsorptionNullZonesThrowsIllegalArgumentException() {
        UserInputConfig config = new UserInputConfig();
        config.noSelfAbsorption = true;

        assertThrows(IllegalArgumentException.class, () ->
                service.synthesizeZonesWithAblationFlags(
                        zoneSpectra, null, profile, scaleFactor, config, new Random(42L)));
    }
}
