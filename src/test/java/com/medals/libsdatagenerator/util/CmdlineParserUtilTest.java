package com.medals.libsdatagenerator.util;

import com.medals.libsdatagenerator.model.UserInputConfig;
import org.apache.commons.cli.CommandLine;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

public class CmdlineParserUtilTest {

    private final CmdlineParserUtil parserUtil = new CmdlineParserUtil();

    @Test
    @DisplayName("Calibration parser should accept -mt, -mg, and -hc options")
    void testCalibrationParserNewOptions() {
        String[] args = {
                "-i", "/path/to/dataset/469",
                "-c", "C-0.279,Cr-11.93,Fe-87.791",
                "-mt", "Ferritic_Stainless_Steel",
                "-mg", "469",
                "-hc", "2",
                "-z", "2"
        };

        CommandLine cmd = parserUtil.parseCommandLineArgsForCalibration(args);
        assertNotNull(cmd);
        assertEquals("/path/to/dataset/469", cmd.getOptionValue("i"));
        assertEquals("Ferritic_Stainless_Steel", cmd.getOptionValue("mt"));
        assertEquals("469", cmd.getOptionValue("mg"));
        assertEquals("2", cmd.getOptionValue("hc"));
        assertEquals("2", cmd.getOptionValue("z"));
    }

    @Test
    @DisplayName("Forward generator parser and UserInputConfig should support --inject-residuals and --residuals-prob")
    void testForwardGeneratorResidualsFlags() {
        String[] args = {
                "-c", "Fe-98,C-2",
                "-ir",
                "-rp", "0.35"
        };

        CommandLine cmd = parserUtil.parseCommandLineArgsForLIBSGeneration(args);
        assertNotNull(cmd);
        assertTrue(cmd.hasOption("ir"));
        assertEquals("0.35", cmd.getOptionValue("rp"));

        UserInputConfig config = new UserInputConfig(cmd);
        assertTrue(config.injectResiduals);
        assertEquals(0.35, config.residualsProbability, 1e-6);
    }

    @Test
    @DisplayName("Forward generator defaults injectResiduals to false and residualsProbability to 0.3 when omitted")
    void testForwardGeneratorResidualsDefaults() {
        String[] args = {"-c", "Fe-98,C-2"};
        CommandLine cmd = parserUtil.parseCommandLineArgsForLIBSGeneration(args);
        assertNotNull(cmd);
        assertFalse(cmd.hasOption("ir"));

        UserInputConfig config = new UserInputConfig(cmd);
        assertFalse(config.injectResiduals);
        assertEquals(0.30, config.residualsProbability, 1e-6);
    }

    @Test
    @DisplayName("Forward generator defaults noSpectralResponse and noSelfAbsorption to false")
    void testForwardGeneratorAblationFlagsDefaults() {
        UserInputConfig defaultConfig = new UserInputConfig();
        assertFalse(defaultConfig.noSpectralResponse);
        assertFalse(defaultConfig.noSelfAbsorption);

        String[] args = {"-c", "Fe-98,C-2"};
        CommandLine cmd = parserUtil.parseCommandLineArgsForLIBSGeneration(args);
        assertNotNull(cmd);
        assertFalse(cmd.hasOption("nsr"));
        assertFalse(cmd.hasOption("nsa"));

        UserInputConfig config = new UserInputConfig(cmd);
        assertFalse(config.noSpectralResponse);
        assertFalse(config.noSelfAbsorption);
    }

    @Test
    @DisplayName("Forward generator parses short -nsr and -nsa ablation flags individually and combined")
    void testForwardGeneratorAblationShortFlags() {
        CommandLine cmdNsr = parserUtil.parseCommandLineArgsForLIBSGeneration(
                new String[]{"-c", "Fe-98,C-2", "-nsr"});
        assertNotNull(cmdNsr);
        UserInputConfig cfgNsr = new UserInputConfig(cmdNsr);
        assertTrue(cfgNsr.noSpectralResponse);
        assertFalse(cfgNsr.noSelfAbsorption);

        CommandLine cmdNsa = parserUtil.parseCommandLineArgsForLIBSGeneration(
                new String[]{"-c", "Fe-98,C-2", "-nsa"});
        assertNotNull(cmdNsa);
        UserInputConfig cfgNsa = new UserInputConfig(cmdNsa);
        assertFalse(cfgNsa.noSpectralResponse);
        assertTrue(cfgNsa.noSelfAbsorption);

        CommandLine cmdAll = parserUtil.parseCommandLineArgsForLIBSGeneration(
                new String[]{"-c", "Fe-98,C-2", "-mt", "Ferritic_Stainless_Steel", "-mg", "469",
                        "-ntz", "-nsr", "-nsa", "-v", "-vm", "2", "-n", "10", "-sd", "42"});
        assertNotNull(cmdAll);
        UserInputConfig cfgAll = new UserInputConfig(cmdAll);
        assertFalse(cfgAll.twoZone);
        assertTrue(cfgAll.noSpectralResponse);
        assertTrue(cfgAll.noSelfAbsorption);
        assertTrue(cfgAll.performVariations);
    }

    @Test
    @DisplayName("Forward generator parses long --no-spectral-response and --no-self-absorption flags")
    void testForwardGeneratorAblationLongFlags() {
        CommandLine cmd = parserUtil.parseCommandLineArgsForLIBSGeneration(
                new String[]{"-c", "Fe-98,C-2", "--no-spectral-response", "--no-self-absorption"});
        assertNotNull(cmd);
        assertTrue(cmd.hasOption("nsr"));
        assertTrue(cmd.hasOption("nsa"));

        UserInputConfig config = new UserInputConfig(cmd);
        assertTrue(config.noSpectralResponse);
        assertTrue(config.noSelfAbsorption);
    }
}
