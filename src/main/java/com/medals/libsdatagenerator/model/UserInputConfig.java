package com.medals.libsdatagenerator.model;

import com.medals.libsdatagenerator.controller.LIBSDataGenConstants;
import com.medals.libsdatagenerator.model.nist.NistUrlOptions.ClassLabelType;
import com.medals.libsdatagenerator.model.nist.NistUrlOptions.IntensityScale;
import com.medals.libsdatagenerator.model.nist.NistUrlOptions.MaxIonCharge;
import com.medals.libsdatagenerator.model.nist.NistUrlOptions.MinRelativeIntensity;
import com.medals.libsdatagenerator.model.nist.NistUrlOptions.VariationMode;
import com.medals.libsdatagenerator.model.nist.NistUrlOptions.WavelengthCondition;
import com.medals.libsdatagenerator.model.nist.NistUrlOptions.WavelengthUnit;
import com.medals.libsdatagenerator.util.CommonUtils;
import org.apache.commons.cli.CommandLine;

/**
 * A single, immutable configuration object that holds all user-provided parameters.
 * @author Siddharth Prince | 02:47
 */
public class UserInputConfig {

    // --- Input Modes ---
    public String compositionInput;
    public String overviewGuid;
    public boolean isCompositionMode;
    public boolean isSeriesMode;

    // --- Variation Parameters ---
    public final boolean performVariations;
    public final int numSamples;
    public final VariationMode variationMode;
    public final double relativeStdDeviation;
    public final ClassLabelType classLabelType;
    public final boolean classLabelTypeExplicitlySet;
    public final boolean scaleCoating;
    public final Long seed;
    public final int numDecimalPlaces;


    // --- NIST API Parameters ---
    public String minWavelength;
    public String maxWavelength;
    public String resolution;
    public String plasmaTemp;
    public String electronDensity;
    public WavelengthUnit wavelengthUnit;
    public WavelengthCondition wavelengthCondition;
    public MaxIonCharge maxIonCharge;
    public MinRelativeIntensity minRelativeIntensity;
    public IntensityScale intensityScale;

    // --- File/Execution Parameters ---
    public String csvDirPath;
    public boolean appendMode;
    public boolean forceFetch;
    public boolean genStats;
    public boolean noInstrumentProfile;
    private static boolean debugMode;

    // --- Miscellaneous Parameters ---
    public String materialGrade;
    public String materialType;
    public boolean twoZone;
    public boolean noSpectralResponse;
    public boolean noSelfAbsorption;
    public boolean injectResiduals;
    public double residualsProbability;
    public String instrumentName;

    /**
     * Default constructor for manual configuration.
     */
    public UserInputConfig() {
        this.isCompositionMode = false;
        this.isSeriesMode = false;
        this.compositionInput = null;
        this.overviewGuid = null;
        this.performVariations = false;
        this.numSamples = 0;
        this.variationMode = VariationMode.DIRICHLET;
        this.relativeStdDeviation = 0.05;
        this.classLabelType = ClassLabelType.COMPOSITION_PERCENTAGE;
        this.classLabelTypeExplicitlySet = false;
        this.scaleCoating = false;
        this.seed = null;
        this.numDecimalPlaces = 3;
        
        // Default NIST params
        this.minWavelength = "340";
        this.maxWavelength = "900";
        this.resolution = "1000";
        this.plasmaTemp = "1";
        this.electronDensity = "1e17";
        this.wavelengthUnit = WavelengthUnit.NANOMETER;
        this.wavelengthCondition = WavelengthCondition.DEFAULT;
        this.maxIonCharge = MaxIonCharge.TWO_PLUS;
        this.minRelativeIntensity = MinRelativeIntensity.POINT_ZERO_ONE;
        this.intensityScale = IntensityScale.ENERGY_FLUX;
        
        this.csvDirPath = CommonUtils.DATA_PATH;
        this.appendMode = true;
        this.forceFetch = false;
        this.genStats = false;
        this.noInstrumentProfile = true;
        UserInputConfig.debugMode = false;

        this.materialGrade = null;
        this.materialType = null;
        this.noSpectralResponse = false;
        this.noSelfAbsorption = false;
        this.injectResiduals = false;
        this.residualsProbability = 0.30;
        this.instrumentName = LIBSDataGenConstants.SYNTH_GEN_FLOW;
    }

    /**
     * Constructs the configuration object by parsing the command-line arguments.
     * This is the single source of truth for all runtime parameters.
     */
    public UserInputConfig(CommandLine cmd) {
        // Determine input mode
        this.isCompositionMode = cmd.hasOption(LIBSDataGenConstants.CMD_OPT_COMPOSITION_SHORT);
        this.isSeriesMode = cmd.hasOption(LIBSDataGenConstants.CMD_OPT_SERIES_SHORT);
        this.compositionInput = cmd.getOptionValue(isCompositionMode ? LIBSDataGenConstants.CMD_OPT_COMPOSITION_SHORT : LIBSDataGenConstants.CMD_OPT_SERIES_SHORT);
        this.overviewGuid = cmd.getOptionValue(LIBSDataGenConstants.CMD_OPT_OVERVIEW_GUID_SHORT);

        // Variation parameters
        this.performVariations = cmd.hasOption(LIBSDataGenConstants.CMD_OPT_COMP_VAR_SHORT);
        this.numSamples = Integer.parseInt(cmd.getOptionValue(LIBSDataGenConstants.CMD_OPT_NUM_VARS_SHORT, "20"));
        this.variationMode = VariationMode.fromOption(Integer.parseInt(cmd.getOptionValue(LIBSDataGenConstants.CMD_OPT_VAR_MODE_SHORT, "1")));
        this.relativeStdDeviation = Double.parseDouble(cmd.getOptionValue(LIBSDataGenConstants.CMD_OPT_RELATIVE_STD_DEVIATION_SHORT, "0.05"));
        this.classLabelTypeExplicitlySet = cmd.hasOption(LIBSDataGenConstants.CMD_OPT_CLASS_TYPE_SHORT);
        this.classLabelType = ClassLabelType.fromOption(Integer.parseInt(cmd.getOptionValue(LIBSDataGenConstants.CMD_OPT_CLASS_TYPE_SHORT, "1")));
        this.scaleCoating = !cmd.hasOption(LIBSDataGenConstants.CMD_OPT_SCALE_COATING_SHORT);
        // Parse seed if present
        if (cmd.hasOption(LIBSDataGenConstants.CMD_OPT_SEED_SHORT)) {
            try {
                this.seed = Long.parseLong(cmd.getOptionValue(LIBSDataGenConstants.CMD_OPT_SEED_SHORT));
            } catch (NumberFormatException e) {
                throw new IllegalArgumentException("Invalid seed value. Must be a valid long integer.", e);
            }
        } else {
            this.seed = null;
        }
        try {
            this.numDecimalPlaces = Integer.parseInt(cmd.getOptionValue(LIBSDataGenConstants.CMD_OPT_N_DECIMAL_PLACES_SHORT, LIBSDataGenConstants.DEFAULT_N_DECIMAL_PLACES));
            if (this.numDecimalPlaces < 0) {
                throw new IllegalArgumentException("Invalid number of decimal places. Must be a valid positive integer.");
            }
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException("Invalid number of decimal places. Must be a valid positive integer.", e);
        }

        // NIST API parameters
        this.minWavelength = cmd.getOptionValue(LIBSDataGenConstants.CMD_OPT_MIN_WAVELENGTH_SHORT, "340");
        this.maxWavelength = cmd.getOptionValue(LIBSDataGenConstants.CMD_OPT_MAX_WAVELENGTH_SHORT, "900");
        this.resolution = cmd.getOptionValue(LIBSDataGenConstants.CMD_OPT_RESOLUTION_SHORT, "1000");
        this.plasmaTemp = cmd.getOptionValue(LIBSDataGenConstants.CMD_OPT_PLASMA_TEMP_SHORT, "1");
        this.electronDensity = cmd.getOptionValue(LIBSDataGenConstants.CMD_OPT_ELECTRON_DENSITY_SHORT, "1e17");
        this.wavelengthUnit = WavelengthUnit.fromOption(Integer.parseInt(cmd.getOptionValue(LIBSDataGenConstants.CMD_OPT_WAVELENGTH_UNIT_SHORT, "2")));
        this.wavelengthCondition = WavelengthCondition.fromOption(Integer.parseInt(cmd.getOptionValue(LIBSDataGenConstants.CMD_OPT_WAVELENGTH_CONDITION_SHORT, "1")));
        this.maxIonCharge = MaxIonCharge.fromOption(Integer.parseInt(cmd.getOptionValue(LIBSDataGenConstants.CMD_OPT_MAX_ION_CHARGE_SHORT, "2")));
        this.minRelativeIntensity = MinRelativeIntensity.fromOption(Integer.parseInt(cmd.getOptionValue(LIBSDataGenConstants.CMD_OPT_MIN_RELATIVE_INTENSITY_SHORT, "3")));
        this.intensityScale = IntensityScale.fromOption(Integer.parseInt(cmd.getOptionValue(LIBSDataGenConstants.CMD_OPT_INTENSITY_SCALE_SHORT, "1")));

        // File/Execution parameters
        this.csvDirPath = cmd.getOptionValue(LIBSDataGenConstants.CMD_OPT_OUTPUT_PATH_SHORT, CommonUtils.DATA_PATH);
        this.appendMode = !cmd.hasOption(LIBSDataGenConstants.CMD_OPT_NO_APPEND_MODE_SHORT);
        this.forceFetch = cmd.hasOption(LIBSDataGenConstants.CMD_OPT_FORCE_FETCH_SHORT);
        this.genStats = cmd.hasOption(LIBSDataGenConstants.CMD_OPT_GEN_STATS_SHORT);
        this.noInstrumentProfile = cmd.hasOption(LIBSDataGenConstants.CMD_OPT_NO_INSTRUMENT_PROFILE_SHORT);
        debugMode = cmd.hasOption(LIBSDataGenConstants.CMD_OPT_DEBUG_MODE_SHORT);

        // Misc params
        this.materialGrade = cmd.getOptionValue(LIBSDataGenConstants.CMD_OPT_MATERIAL_GRADE_NAME_SHORT, null);
        this.materialType = cmd.getOptionValue(LIBSDataGenConstants.CMD_OPT_MATERIAL_TYPE_SHORT, null);
        this.twoZone = !cmd.hasOption(LIBSDataGenConstants.CMD_OPT_NO_TWO_ZONE_SHORT);
        this.noSpectralResponse = cmd.hasOption(LIBSDataGenConstants.CMD_OPT_NO_SPECTRAL_RESPONSE_SHORT);
        this.noSelfAbsorption = cmd.hasOption(LIBSDataGenConstants.CMD_OPT_NO_SELF_ABSORPTION_SHORT);
        this.injectResiduals = cmd.hasOption(LIBSDataGenConstants.CMD_OPT_INJECT_RESIDUALS_SHORT);
        this.residualsProbability = Double.parseDouble(cmd.getOptionValue(LIBSDataGenConstants.CMD_OPT_RESIDUALS_PROB_SHORT, "0.30"));
    }

    public static boolean debugModeEnabled() {
        return debugMode;
    }

    public static void setDebugMode(boolean debugMode) {
        UserInputConfig.debugMode = debugMode;
    }

}
